import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.engine.risks import Facts, ReqFact, find_risks
from app.engine.schemas import RiskDraft
from app.models import ClientMessage, ClientResponse, Project, Requirement, Risk
from app.services import graph


def facts(db: Session, project: Project) -> Facts:
    db.flush()
    reqs = db.scalars(select(Requirement).where(Requirement.project_id == project.id).order_by(Requirement.ref)).all()
    messages = db.scalars(select(ClientMessage).where(ClientMessage.project_id == project.id).order_by(ClientMessage.created_at)).all()
    answers = db.scalars(select(ClientResponse).where(ClientResponse.project_id == project.id)).all()
    nodes, links = graph.as_engine(*graph.load(db, project.id))
    rows = []
    for r in reqs:
        first = r.sources[-1] if r.sources else None
        label = "" if not first else "Client answer" if first.response_id else "Client message"
        rows.append(ReqFact(
            ref=r.ref, title=r.title, category=r.category, approval=r.approval_status, capability=r.capability,
            risk=r.risk, question=r.question, quote=first.quote if first else "", source_label=label,
            excluded=r.excluded, is_scope_change=r.is_scope_change))
    return Facts(
        project_type=project.project_type, client_text="\n".join([m.body for m in messages] + [a.answer for a in answers]),
        requirements=rows, nodes=nodes, links=links,
        injection_flags=sorted({f for m in messages for f in m.injection_flags}))


def rescan(db: Session, project: Project) -> int:
    """Add newly detected risks and mark the ones whose cause is gone.

    A user's decision (resolved, dismissed, tracking) is never overwritten.
    """
    found = {r.fingerprint: r for r in find_risks(facts(db, project))}
    existing = {r.fingerprint: r for r in db.scalars(select(Risk).where(Risk.project_id == project.id)).all()}
    refs = {r.ref: r.id for r in db.scalars(select(Requirement).where(Requirement.project_id == project.id)).all()}
    added = 0
    for fingerprint, draft in found.items():
        risk = existing.get(fingerprint)
        if risk is None:
            db.add(to_row(project.id, draft, refs))
            added += 1
        else:
            risk.cleared = False
            if risk.status in ("open", "tracking"):
                risk.title, risk.severity, risk.why = draft.title, draft.severity, draft.why
                risk.source_text, risk.source_label = draft.source_text, draft.source_label
                risk.question, risk.consequence = draft.question, draft.consequence
    for fingerprint, risk in existing.items():
        if fingerprint not in found and risk.kind not in ("ai_observation", "change"):
            risk.cleared = True
    db.flush()
    return added


def to_row(project_id: uuid.UUID, d: RiskDraft, refs: dict[str, uuid.UUID], engine: str = "rules") -> Risk:
    return Risk(
        project_id=project_id, fingerprint=d.fingerprint[:160], kind=d.kind, title=d.title[:200], severity=d.severity,
        source_text=d.source_text, source_label=d.source_label, why=d.why, consequence=d.consequence,
        question=d.question, engine=engine, requirement_id=refs.get(d.requirement_ref or ""))
