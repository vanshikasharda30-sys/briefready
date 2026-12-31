from fastapi import APIRouter, status
from sqlalchemy import select

from app import schemas as s
from app.config import get_settings
from app.deps import DB, AIBudget, CurrentUser, ReadProject, WriteProject
from app.errors import conflict
from app.models import ActivityEvent, ClientMessage, Project
from app.services import requirements, views
from app.services.history import log_event

router = APIRouter(tags=["Projects"])


@router.get("/ai/status", response_model=s.AIStatus)
def ai_status():
    cfg = get_settings()
    return s.AIStatus(live_available=cfg.ai_configured, model=cfg.openai_model if cfg.ai_configured else None,
                      provider="OpenAI" if cfg.ai_configured else None)


@router.get("/dashboard", response_model=s.DashboardOut)
def dashboard(user: CurrentUser, db: DB):
    rows = list(db.scalars(select(Project).where(Project.owner_id == user.id).order_by(Project.updated_at.desc())).all())
    projects = views.projects(db, rows)
    events = db.execute(select(ActivityEvent, Project.name).join(Project).where(Project.owner_id == user.id)
                        .order_by(ActivityEvent.created_at.desc()).limit(12)).all()
    activity = [s.ActivityOut.model_validate(e).model_copy(update={"project_name": name}) for e, name in events]
    return s.DashboardOut(
        total_projects=len(rows), pending_approvals=sum(p.counts.pending for p in projects),
        confirmed_requirements=sum(p.counts.confirmed for p in projects),
        unresolved_risks=sum(p.counts.open_risks for p in projects), projects=projects, activity=activity)


@router.post("/projects", response_model=s.ProjectOut, status_code=status.HTTP_201_CREATED, dependencies=[AIBudget])
def create_project(body: s.ProjectIn, user: CurrentUser, db: DB):
    project = Project(owner_id=user.id, name=body.name, client_name=body.client_name,
                      ai_consent=body.ai_consent and not user.is_demo)
    db.add(project)
    db.flush()
    log_event(db, project, user.id, "project_created", f"Created the project “{project.name}”")
    requirements.analyse_original(db, project, user.id, body.message)
    db.commit()
    return views.projects(db, [project])[0]


@router.get("/projects/{project_id}", response_model=s.ProjectOut)
def get_project(project: ReadProject, db: DB):
    return views.projects(db, [project])[0]


@router.patch("/projects/{project_id}", response_model=s.ProjectOut)
def update_project(body: s.ProjectPatch, project: WriteProject, user: CurrentUser, db: DB):
    if body.ai_consent and user.is_demo:
        raise conflict("demo_account", "The demo workspace always uses the built-in rule engine.")
    for field, value in body.model_dump(exclude_none=True).items():
        setattr(project, field, value)
    log_event(db, project, user.id, "project_updated", "Updated the project settings")
    db.commit()
    return views.projects(db, [project])[0]


@router.delete("/projects/{project_id}", status_code=204)
def delete_project(project: WriteProject, db: DB):
    """Deletes the project and everything in it. This cannot be undone."""
    db.delete(project)
    db.commit()


@router.get("/projects/{project_id}/messages", response_model=list[s.MessageOut])
def list_messages(project: ReadProject, db: DB):
    return db.scalars(select(ClientMessage).where(ClientMessage.project_id == project.id).order_by(ClientMessage.created_at)).all()


@router.post("/projects/{project_id}/messages", response_model=s.FollowUpResult, status_code=201, dependencies=[AIBudget])
def add_follow_up(body: s.FollowUpIn, project: WriteProject, user: CurrentUser, db: DB):
    """A later message from the real client. Requests outside the approved scope are flagged."""
    message, result = requirements.follow_up(db, project, user.id, body.text)
    db.commit()
    return {"message": message, "result": result}
