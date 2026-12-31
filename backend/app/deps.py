import uuid
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.errors import AppError, not_found
from app.models import AuthSession, Project, User, now
from app.security import COOKIE, hash_token, limiter

DB = Annotated[Session, Depends(get_db)]


def current_user(request: Request, db: DB) -> User:
    token = request.cookies.get(COOKIE)
    if token:
        user = db.scalar(select(User).join(AuthSession).where(
            AuthSession.token_hash == hash_token(token), AuthSession.expires_at > now()))
        if user:
            return user
    raise AppError(401, "not_signed_in", "Please sign in to continue.")


CurrentUser = Annotated[User, Depends(current_user)]


def _owned(db: Session, user: User, project_id: uuid.UUID, lock: bool) -> Project:
    query = select(Project).where(Project.id == project_id, Project.owner_id == user.id)
    project = db.scalar(query.with_for_update() if lock else query)
    if not project:
        # The same answer for "does not exist" and "belongs to someone else".
        raise not_found("Project")
    return project


def read_project(project_id: uuid.UUID, user: CurrentUser, db: DB) -> Project:
    return _owned(db, user, project_id, lock=False)


def write_project(project_id: uuid.UUID, user: CurrentUser, db: DB) -> Project:
    """Row lock: edits to one project are applied one after another."""
    return _owned(db, user, project_id, lock=True)


ReadProject = Annotated[Project, Depends(read_project)]
WriteProject = Annotated[Project, Depends(write_project)]


def in_project[T](db: Session, model: type[T], project: Project, entity_id: uuid.UUID, what: str) -> T:
    row = db.scalar(select(model).where(model.id == entity_id, model.project_id == project.id))
    if not row:
        raise not_found(what)
    return row


def ai_budget(user: CurrentUser) -> None:
    """Analysis and simulation are the expensive calls."""
    limiter.check(f"ai:{user.id}", limit=60, seconds=600)


AIBudget = Depends(ai_budget)
