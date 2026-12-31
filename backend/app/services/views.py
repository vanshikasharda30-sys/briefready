"""Assembles response objects."""

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app import schemas as s
from app.engine.catalog import EDGE_WHY
from app.models import (
    ChangeProposal,
    ClientResponse,
    Project,
    ProjectVersion,
    Requirement,
    RequirementSource,
    Risk,
    SimulatorSession,
)
from app.services import graph
from app.services.requirements import verified_sources, why_not_confirmed


def projects(db: Session, rows: list[Project]) -> list[s.ProjectOut]:
    ids = [p.id for p in rows]
    out = {p.id: s.ProjectOut.model_validate(p) for p in rows}
    for o in out.values():
        o.counts = s.Counts()
    if not ids:
        return []
    for pid, category, status, n in db.execute(
        select(Requirement.project_id, Requirement.category, Requirement.approval_status, func.count())
        .where(Requirement.project_id.in_(ids)).group_by(Requirement.project_id, Requirement.category, Requirement.approval_status)):
        c = out[pid].counts
        if status == "rejected":
            continue
        c.requirements += n
        setattr(c, category, getattr(c, category) + n)
        if status == "approved":
            c.approved += n
        elif category == "confirmed":
            c.pending += n

    def tally(model, attr: str, *where) -> None:
        for pid, n in db.execute(select(model.project_id, func.count()).where(model.project_id.in_(ids), *where).group_by(model.project_id)):
            setattr(out[pid], attr, n)

    for pid, n in db.execute(select(Risk.project_id, func.count()).where(
            Risk.project_id.in_(ids), Risk.status.in_(("open", "tracking")), Risk.cleared.is_(False)).group_by(Risk.project_id)):
        out[pid].counts.open_risks = n
    tally(ClientResponse, "answers")
    tally(SimulatorSession, "simulations")
    tally(ProjectVersion, "versions")
    tally(ChangeProposal, "draft_changes", ChangeProposal.status == "draft")
    tally(ChangeProposal, "applied_changes", ChangeProposal.status == "applied")
    return [out[p.id] for p in rows]


def requirement(r: Requirement) -> s.RequirementOut:
    blocked = None
    if r.category != "confirmed":
        blocked = {
            "unclear": "The client's words can be read in more than one way. Record a real answer to settle it.",
            "missing": "The client has not said anything about this yet. Ask, then record the answer.",
            "contradiction": "The client's statements conflict. Ask which one is right, then record the answer.",
        }[r.category]
    elif reason := why_not_confirmed(r):
        blocked = reason
    verified = verified_sources(r)
    return s.RequirementOut(
        **{f: getattr(r, f) for f in ("id", "ref", "title", "description", "category", "confidence", "risk", "question",
           "approval_status", "origin", "capability", "excluded", "is_scope_change", "note", "updated_at")},
        sources=[
            s.SourceOut(id=x.id, kind="message" if x.message_id else "response", document_id=x.message_id or x.response_id,
                quote=x.quote, start=x.start, end=x.end, superseded=x.superseded, question=x.response.question if x.response else "",
                is_sample=bool(x.response and x.response.is_sample))
            for x in verified],
        approvable=blocked is None, blocked_reason=blocked)


def requirement_list(db: Session, project_id: uuid.UUID) -> list[s.RequirementOut]:
    rows = db.scalars(
        select(Requirement).where(Requirement.project_id == project_id).order_by(Requirement.ref).options(
            selectinload(Requirement.sources).selectinload(RequirementSource.message),
            selectinload(Requirement.sources).selectinload(RequirementSource.response))).all()
    return [requirement(r) for r in rows]


def project_graph(db: Session, project: Project) -> s.GraphOut:
    nodes, deps = graph.load(db, project.id)
    key = {n.id: n.key for n in nodes}
    return s.GraphOut(
        generated=project.map_generated_at is not None,
        nodes=[s.NodeOut.model_validate(n) for n in nodes],
        edges=[s.EdgeOut(id=d.id, source_id=d.source_id, target_id=d.target_id, kind=d.kind, origin=d.origin,
                         why=EDGE_WHY.get((key[d.source_id], key[d.target_id]), "")) for d in deps])


def change(db: Session, project: Project, p: ChangeProposal, preview: bool = True) -> s.ChangeOut:
    req = db.get(Requirement, p.requirement_id)
    out = s.ChangeOut(
        **{f: getattr(p, f) for f in ("id", "requirement_id", "status", "old_title", "old_text", "new_title", "new_text",
           "explanation", "engine", "notice", "risk_changes", "ai_suggestions", "created_at", "decided_at")},
        requirement_ref=req.ref, is_what_if=p.response_id is None,
        is_stale=p.status == "draft" and p.base_revision != project.revision,
        impacts=[s.ImpactOut.model_validate(i) for i in p.impacts])
    if preview and p.status == "draft":
        out.preview_nodes, out.preview_edges = _preview(db, project, p)
    return out


def _preview(db: Session, project: Project, p: ChangeProposal) -> tuple[list[s.PreviewNode], list[s.PreviewEdge]]:
    """The map as it would look with every proposed change accepted. Nothing is saved."""
    nodes, deps = graph.load(db, project.id)
    impact = {i.key: i for i in p.impacts}
    out = [
        s.PreviewNode(key=n.key, label=n.label, group=n.group, status=n.status, x=n.x, y=n.y,
            reach=impact[n.key].reach if n.key in impact else None, obsolete=n.key in impact and impact[n.key].obsolete)
        for n in nodes]
    placed = list(nodes)
    for i in p.impacts:
        if i.reach == "new" and i.key not in {n.key for n in nodes}:
            x, y = graph.place(placed, i.group)
            node = s.PreviewNode(key=i.key, label=i.label, group=i.group, status="suggested", x=x, y=y, reach="new")
            out.append(node)
            placed.append(node)
    key = {n.id: n.key for n in nodes}
    edges = [s.PreviewEdge(source=key[d.source_id], target=key[d.target_id], kind=d.kind) for d in deps]
    edges += [s.PreviewEdge(**e, new=True) for e in p.new_edges]
    return out, edges


