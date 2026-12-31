"""Change proposals: analyse first, apply only what the user accepts, delete nothing."""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai import service as ai
from app.engine.catalog import CAPABILITIES
from app.engine.impact import Analysis, analyse
from app.engine.text import detect, is_undecided
from app.errors import conflict, invalid
from app.models import (
    ChangeImpact,
    ChangeProposal,
    ClientResponse,
    Dependency,
    GraphNode,
    Project,
    Requirement,
    Risk,
    now,
)
from app.services import graph, history, requirements


def propose(
    db: Session, project: Project, user_id: uuid.UUID | None, req: Requirement, new_text: str,
    from_client: bool, channel: str = "other", new_title: str = "", is_sample: bool = False,
) -> ChangeProposal:
    if req.approval_status != "approved":
        raise conflict("not_approved", f"{req.ref} is not approved yet, so you can edit it directly.")
    if not project.map_generated_at:
        raise conflict("no_map", "Generate the project map first. Impact analysis follows its dependencies.")
    if requirements._plain(new_text) in (requirements._plain(req.description), requirements._plain(_current_words(req))):
        raise invalid("no_change", "The new decision is the same as the current one.")
    proposal = ChangeProposal(
        project_id=project.id, requirement_id=req.id, old_title=req.title, old_text=_current_words(req),
        new_title=(new_title.strip() or _title_for(req, new_text))[:200], new_text=new_text, base_revision=project.revision)
    if from_client:
        proposal.response_id = _client_statement(db, project, req, new_text, channel, is_sample).id
    db.add(proposal)
    _run_analysis(db, project, req, proposal)
    history.log_event(db, project, user_id, "change_proposed",
        f"Analysed a change to {req.ref}: {proposal.old_title} → {proposal.new_title}", impacts=len(proposal.impacts))
    db.flush()
    return proposal


def _client_statement(db: Session, project: Project, req: Requirement, text: str, channel: str, is_sample: bool) -> ClientResponse:
    requirements.reject_simulated(db, project.id, text)
    if is_undecided(text):
        raise invalid("undecided", "The client has not decided yet. Save this as a what-if, or record their final decision.")
    row = ClientResponse(project_id=project.id, requirement_id=req.id, question=f"Change to {req.ref}: {req.title}"[:500],
        answer=text, channel=channel, is_sample=is_sample)
    db.add(row)
    db.flush()
    return row


def _current_words(req: Requirement) -> str:
    sources = requirements.verified_sources(req)
    return sources[-1].quote if sources else req.description


def _title_for(req: Requirement, text: str) -> str:
    base = req.title.split(":")[0].removeprefix("Not included").strip() or req.title
    wanted = [d.key for d in detect(text) if d.stance == "affirmed"]
    if wanted and req.capability not in wanted:
        return f"{base}: {CAPABILITIES[wanted[0]].label}"
    return req.title


def _run_analysis(db: Session, project: Project, req: Requirement, proposal: ChangeProposal) -> None:
    nodes, deps = graph.load(db, project.id)
    g_nodes, links = graph.as_engine(nodes, deps)
    by_key = {n.key: n for n in nodes}
    linked = {n.key for n in nodes if n.requirement_id == req.id} | {graph.node_key(req)}
    result = analyse(g_nodes, links, linked & by_key.keys(), proposal.old_text, proposal.new_text)

    proposal.base_revision = project.revision
    proposal.impacts = [
        ChangeImpact(position=i, node_id=by_key[x.key].id if x.key in by_key else None, key=x.key, label=x.label, group=x.group,
                     reach=x.reach, obsolete=x.obsolete, depth=x.depth, path=x.path, reason=x.reason)
        for i, x in enumerate(result.impacts)]
    proposal.new_edges = [{"source": e.source, "target": e.target, "kind": e.kind} for e in result.new_edges]
    proposal.risk_changes = _risk_changes(db, project, result, by_key)

    keys = set(by_key) | {i.key for i in result.impacts}
    explained, engine = ai.explain_impact(proposal.old_text, proposal.new_text, result, keys, live=project.ai_consent)
    proposal.explanation, proposal.engine, proposal.notice = explained.explanation, engine.name, engine.notice
    labels = {k: n.label for k, n in by_key.items()} | {i.key: i.label for i in result.impacts}
    proposal.ai_suggestions = [
        {"source": labels[x.source], "target": labels[x.target], "why": x.why} for x in explained.suggested_links]


def _risk_changes(db: Session, project: Project, result: Analysis, by_key: dict[str, GraphNode]) -> dict:
    new = [
        {"fingerprint": f"change:{i.key}:{n}", "title": r.title, "severity": r.severity, "why": r.why,
         "consequence": r.consequence, "question": r.question}
        for i in result.impacts if i.reach == "new" for n, r in enumerate(CAPABILITIES[i.key].risks)]
    # Risks brought in earlier by a component that is now going away.
    leaving = [f"change:{i.key}:" for i in result.impacts if i.obsolete]
    open_risks = db.scalars(select(Risk).where(Risk.project_id == project.id, Risk.status.in_(("open", "tracking")))).all()
    easing = [r.title for r in open_risks if any(r.fingerprint.startswith(p) for p in leaving)]
    return {"new": new, "easing": easing}


def reanalyse(db: Session, project: Project, user_id: uuid.UUID, proposal: ChangeProposal) -> None:
    _need_draft(proposal)
    req = db.get(Requirement, proposal.requirement_id)
    if req.approval_status != "approved":
        raise conflict("not_approved", f"{req.ref} is no longer approved. Edit it directly instead.")
    proposal.old_title, proposal.old_text = req.title, _current_words(req)
    _run_analysis(db, project, req, proposal)
    history.log_event(db, project, user_id, "change_proposed", f"Re-analysed the change to {req.ref}")


def confirm_with_client(db: Session, project: Project, user_id: uuid.UUID, proposal: ChangeProposal, statement: str, channel: str) -> None:
    """Turn a what-if into a real change by recording what the client actually said."""
    _need_draft(proposal)
    req = db.get(Requirement, proposal.requirement_id)
    proposal.response_id = _client_statement(db, project, req, statement, channel, False).id
    if requirements._plain(statement) != requirements._plain(proposal.new_text):
        proposal.new_text = statement
        proposal.new_title = _title_for(req, statement)[:200]
        _run_analysis(db, project, req, proposal)
    history.log_event(db, project, user_id, "client_response", f"Recorded the client's confirmation of the change to {req.ref}")


def _need_draft(p: ChangeProposal) -> None:
    if p.status != "draft":
        raise conflict("already_decided", f"This change was already {p.status}.")


def reject(db: Session, project: Project, user_id: uuid.UUID, p: ChangeProposal, note: str) -> None:
    _need_draft(p)
    p.status, p.decided_at = "rejected", now()
    history.record_approval(db, project, user_id, "change", p.id, f"{p.old_title} → {p.new_title}", "draft", "rejected", note)
    history.log_event(db, project, user_id, "change_rejected", f"Rejected the change: {p.old_title} → {p.new_title}")


def apply(db: Session, project: Project, user_id: uuid.UUID | None, p: ChangeProposal, accepted: set[uuid.UUID], note: str) -> None:
    _need_draft(p)
    if p.response_id is None:
        raise conflict("what_if_only", "This is a what-if. Record the client's real decision before applying it.")
    if p.base_revision != project.revision:
        raise conflict("stale", "The project changed after this analysis. Analyse again, then review the result.")
    unknown = accepted - {i.id for i in p.impacts}
    if unknown:
        raise invalid("unknown_impact", "The list of accepted components does not match this proposal.")
    req = db.get(Requirement, p.requirement_id)
    response = db.get(ClientResponse, p.response_id)
    nodes, deps = graph.load(db, project.id)
    by_key = {n.key: n for n in nodes}

    # 1. The requirement: old wording stays in the proposal and in earlier versions.
    wanted = [d for d in detect(p.new_text) if d.stance == "affirmed"]
    for source in req.sources:
        source.superseded = True
    requirements.attach_source(req, response, response.answer)
    req.title, req.description = p.new_title, f"The client decided: “{p.new_text}”"
    req.note = ""
    if wanted and req.capability not in {d.key for d in wanted}:
        req.capability = wanted[0].key
        req.risk = "The details of the new decision still need to be agreed."
        req.question = CAPABILITIES[wanted[0].key].question
    elif not wanted and any(d.key == req.capability and d.stance == "negated" for d in detect(p.new_text)):
        req.excluded = True
    history.record_approval(db, project, user_id, "change", p.id, f"{p.old_title} → {p.new_title}", "draft", "applied", note)

    # 2. The components the user accepted. Unticked ones are left exactly as they were.
    fresh = set()
    for impact in p.impacts:
        impact.accepted = impact.id in accepted
        node = by_key.get(impact.key)
        if not impact.accepted:
            continue
        if impact.reach == "new":
            if node is None:
                cap = CAPABILITIES[impact.key]
                node = GraphNode(project_id=project.id, key=impact.key, label=cap.label, group=cap.group,
                    description=cap.description, status="suggested", origin="change")
                node.x, node.y = graph.place(nodes, cap.group)
                db.add(node)
                nodes.append(node)
                by_key[impact.key] = node
            elif node.status == "obsolete":
                node.status = "suggested"
            node.needs_review, node.review_reason = True, impact.reason
            fresh.add(impact.key)
        elif node and impact.obsolete:
            node.status, node.needs_review, node.review_reason = "obsolete", False, impact.reason
        elif node:
            node.needs_review, node.review_reason = True, impact.reason
    own = by_key.get(graph.node_key(req))
    if own and own.status == "obsolete" and not req.excluded:
        own.status = "suggested"  # the new decision is about this component, so it is live again
    db.flush()

    linked = {(d.source_id, d.target_id) for d in deps}
    for e in p.new_edges:
        s, t = by_key.get(e["source"]), by_key.get(e["target"])
        if s and t and "obsolete" not in (s.status, t.status) and (s.id, t.id) not in linked and (s.key in fresh or t.key in fresh):
            db.add(Dependency(project_id=project.id, source_id=s.id, target_id=t.id, kind=e["kind"], origin="change"))

    # 3. Risks that come with the new components.
    have = {r.fingerprint for r in db.scalars(select(Risk).where(Risk.project_id == project.id)).all()}
    for r in p.risk_changes.get("new", []):
        if r["fingerprint"].split(":")[1] in fresh and r["fingerprint"] not in have:
            db.add(Risk(project_id=project.id, kind="change", source_text=p.new_text, source_label="Client decision", **r))
    for risk in db.scalars(select(Risk).where(Risk.project_id == project.id, Risk.kind == "change")).all():
        node = by_key.get(risk.fingerprint.split(":")[1])
        risk.cleared = bool(node and node.status == "obsolete")

    p.status, p.decided_at = "applied", now()
    history.log_event(db, project, user_id, "change_applied", f"Applied the change to {req.ref}: {p.old_title} → {p.new_title}",
        accepted=len(accepted), skipped=len(p.impacts) - len(accepted))
    requirements.changed(db, project)
    history.create_version(db, project, user_id, f"Change: {p.new_title}", f"{p.old_text} → {p.new_text}", proposal_id=p.id)
