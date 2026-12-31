import uuid

from fastapi import APIRouter
from sqlalchemy import select

from app import schemas as s
from app.deps import DB, AIBudget, CurrentUser, ReadProject, WriteProject, in_project
from app.engine.schemas import RequirementDraft
from app.engine.text import detect
from app.errors import conflict, invalid
from app.models import ClientMessage, ClientResponse, Requirement
from app.services import requirements as svc
from app.services import views
from app.services.history import log_event

router = APIRouter(prefix="/projects/{project_id}", tags=["Requirements"])


@router.get("/requirements", response_model=list[s.RequirementOut])
def list_requirements(project: ReadProject, db: DB):
    return views.requirement_list(db, project.id)


@router.post("/requirements", response_model=s.RequirementOut, status_code=201)
def add_requirement(body: s.RequirementIn, project: WriteProject, user: CurrentUser, db: DB):
    """Added by hand. Confirmed only if a quotation from the client's message supports it."""
    message = db.scalar(select(ClientMessage).where(ClientMessage.project_id == project.id, ClientMessage.kind == "original"))
    category = "missing"
    if body.quote:
        if not svc.locate_quote(body.quote, message.body):
            raise invalid("quote_not_found", "Those words are not in the client's message. Copy them exactly.")
        category = "unclear" if svc.is_vague(body.quote) else "confirmed"
    capability = next((d.key for d in detect(body.title)), None)
    draft = RequirementDraft(title=body.title, description=body.description, category=category, confidence="medium",
        quotes=[body.quote] if body.quote else [], risk=body.risk, capability=capability,
        question=body.question or f"Could you tell us more about “{body.title}”?")
    req = svc.add_draft(db, project, draft, message if body.quote else None, svc.next_ref(db, project.id))
    req.origin = "user"
    log_event(db, project, user.id, "requirement_added", f"Added {req.ref} {req.title}")
    svc.changed(db, project)
    db.commit()
    return views.requirement(req)


@router.patch("/requirements/{requirement_id}", response_model=s.RequirementOut)
def edit_requirement(requirement_id: uuid.UUID, body: s.RequirementPatch, project: WriteProject, user: CurrentUser, db: DB):
    req = in_project(db, Requirement, project, requirement_id, "Requirement")
    if req.approval_status == "approved":
        raise conflict("approved_locked", f"{req.ref} is approved. Change it through Change impact so nothing downstream is missed.")
    changes = {k: v for k, v in body.model_dump(exclude_none=True).items() if v != getattr(req, k)}
    if not changes:
        return views.requirement(req)
    target = changes.pop("category", None)
    for field, value in changes.items():
        setattr(req, field, value)
    if "title" in changes and (found := detect(req.title)):
        req.capability = found[0].key
    if target == "confirmed":
        svc.check_confirmable(req)
        req.category, req.note = "confirmed", ""
    elif target:
        req.category = target
    if req.category == "confirmed" and (reason := svc.why_not_confirmed(req)):
        # Rewording can take a requirement beyond what the client said.
        req.category, req.note = "unclear", f"Moved to unclear after your edit: {reason}"
    if req.approval_status == "rejected":
        req.approval_status = "pending"
    log_event(db, project, user.id, "requirement_edited", f"Edited {req.ref} {req.title}", fields=[*changes, *(["category"] if target else [])])
    svc.changed(db, project)
    db.commit()
    return views.requirement(req)


@router.post("/requirements/{requirement_id}/approval", response_model=s.RequirementOut)
def set_approval(requirement_id: uuid.UUID, body: s.ApprovalIn, project: WriteProject, user: CurrentUser, db: DB):
    """Only a confirmed requirement with verified client evidence can be approved."""
    req = in_project(db, Requirement, project, requirement_id, "Requirement")
    svc.set_approval(db, project, user.id, req, body.status, body.note)
    db.commit()
    return views.requirement(req)


@router.get("/responses", response_model=list[s.ResponseOut], tags=["Client answers"])
def list_responses(project: ReadProject, db: DB):
    return db.scalars(select(ClientResponse).where(ClientResponse.project_id == project.id).order_by(ClientResponse.created_at.desc())).all()


@router.post("/responses", response_model=s.ResponseResult, status_code=201, tags=["Client answers"], dependencies=[AIBudget])
def record_response(body: s.ResponseIn, project: WriteProject, user: CurrentUser, db: DB):
    """Record what the real client said. Text copied from the simulator is refused."""
    req = in_project(db, Requirement, project, body.requirement_id, "Requirement") if body.requirement_id else None
    response, result = svc.record_response(db, project, user.id, body.answer, body.question, body.channel, req)
    db.commit()
    return {"response": response, "result": result}
