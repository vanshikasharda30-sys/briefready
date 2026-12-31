import uuid

from fastapi import APIRouter
from sqlalchemy import select

from app import schemas as s
from app.deps import DB, AIBudget, CurrentUser, ReadProject, WriteProject, in_project
from app.models import ChangeProposal, Requirement
from app.services import changes, views

router = APIRouter(prefix="/projects/{project_id}/changes", tags=["Change impact"])


@router.get("", response_model=list[s.ChangeOut])
def list_changes(project: ReadProject, db: DB):
    rows = db.scalars(select(ChangeProposal).where(ChangeProposal.project_id == project.id).order_by(ChangeProposal.created_at.desc())).all()
    return [views.change(db, project, p, preview=False) for p in rows]


@router.post("", response_model=s.ChangeOut, status_code=201, dependencies=[AIBudget])
def propose(body: s.ChangeIn, project: WriteProject, user: CurrentUser, db: DB):
    """Analyse a new version of an approved requirement. Changes nothing in the project."""
    req = in_project(db, Requirement, project, body.requirement_id, "Requirement")
    p = changes.propose(db, project, user.id, req, body.new_text, body.from_real_client, body.channel, body.new_title)
    db.commit()
    return views.change(db, project, p)


@router.get("/{change_id}", response_model=s.ChangeOut)
def get_change(change_id: uuid.UUID, project: ReadProject, db: DB):
    return views.change(db, project, in_project(db, ChangeProposal, project, change_id, "Change"))


@router.post("/{change_id}/reanalyse", response_model=s.ChangeOut, dependencies=[AIBudget])
def reanalyse(change_id: uuid.UUID, project: WriteProject, user: CurrentUser, db: DB):
    p = in_project(db, ChangeProposal, project, change_id, "Change")
    changes.reanalyse(db, project, user.id, p)
    db.commit()
    return views.change(db, project, p)


@router.post("/{change_id}/client-confirmation", response_model=s.ChangeOut, dependencies=[AIBudget])
def confirm(change_id: uuid.UUID, body: s.ConfirmChangeIn, project: WriteProject, user: CurrentUser, db: DB):
    """Record what the real client decided, which turns a what-if into a change that can be applied."""
    p = in_project(db, ChangeProposal, project, change_id, "Change")
    changes.confirm_with_client(db, project, user.id, p, body.statement, body.channel)
    db.commit()
    return views.change(db, project, p)


@router.post("/{change_id}/apply", response_model=s.ChangeOut)
def apply(change_id: uuid.UUID, body: s.ApplyIn, project: WriteProject, user: CurrentUser, db: DB):
    """Apply the change to the components the user accepted. Components are marked, never deleted."""
    p = in_project(db, ChangeProposal, project, change_id, "Change")
    changes.apply(db, project, user.id, p, set(body.accepted), body.note)
    db.commit()
    return views.change(db, project, p)


@router.post("/{change_id}/reject", response_model=s.ChangeOut)
def reject(change_id: uuid.UUID, body: s.NoteIn, project: WriteProject, user: CurrentUser, db: DB):
    p = in_project(db, ChangeProposal, project, change_id, "Change")
    changes.reject(db, project, user.id, p, body.note)
    db.commit()
    return views.change(db, project, p)
