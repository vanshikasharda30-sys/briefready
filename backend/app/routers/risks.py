import uuid

from fastapi import APIRouter
from sqlalchemy import case, select

from app import schemas as s
from app.ai import service as ai
from app.deps import DB, AIBudget, CurrentUser, ReadProject, WriteProject, in_project
from app.engine.risks import find_risks
from app.models import Risk
from app.services import risks as svc
from app.services.history import log_event, record_approval

router = APIRouter(prefix="/projects/{project_id}/risks", tags=["Risks"])

_RANK = case({"critical": 0, "high": 1, "medium": 2, "low": 3}, value=Risk.severity)


def _list(db, project):
    return db.scalars(select(Risk).where(Risk.project_id == project.id).order_by(_RANK, Risk.created_at, Risk.title)).all()


@router.get("", response_model=list[s.RiskOut])
def list_risks(project: ReadProject, db: DB):
    return _list(db, project)


@router.post("/rescan", response_model=s.RescanOut, dependencies=[AIBudget])
def rescan(project: WriteProject, user: CurrentUser, db: DB):
    """Check the project again. Decisions already made about risks are kept."""
    added = svc.rescan(db, project)
    facts = svc.facts(db, project)
    extra, engine = ai.extra_risks(facts.client_text, find_risks(facts), live=project.ai_consent)
    known = {r.fingerprint for r in _list(db, project)}
    for draft in extra:
        if draft.fingerprint[:160] not in known:
            db.add(svc.to_row(project.id, draft, {}, engine.name))
            known.add(draft.fingerprint[:160])
            added += 1
    log_event(db, project, user.id, "risk_scan", f"Checked for risks: {added} new", engine=engine.name)
    db.commit()
    return {"added": added, "engine": engine.name, "notice": engine.notice, "risks": _list(db, project)}


@router.patch("/{risk_id}", response_model=s.RiskOut)
def update_risk(risk_id: uuid.UUID, body: s.RiskPatch, project: WriteProject, user: CurrentUser, db: DB):
    risk = in_project(db, Risk, project, risk_id, "Risk")
    if risk.status != body.status:
        record_approval(db, project, user.id, "risk", risk.id, risk.title, risk.status, body.status, body.note)
        verb = {"open": "Reopened", "tracking": "Now tracking", "resolved": "Resolved", "dismissed": "Dismissed"}[body.status]
        log_event(db, project, user.id, "risk", f"{verb} risk: {risk.title}")
    risk.status, risk.resolution_note = body.status, body.note
    db.commit()
    return risk
