import re

from fastapi import APIRouter, Response
from sqlalchemy import select

from app import schemas as s
from app.deps import DB, CurrentUser, ReadProject, WriteProject
from app.errors import not_found
from app.models import ActivityEvent, ApprovalRecord, Project, ProjectVersion
from app.services import history
from app.services.pdf import build_pdf

router = APIRouter(prefix="/projects/{project_id}", tags=["History and export"])


@router.get("/versions", response_model=list[s.VersionOut])
def list_versions(project: ReadProject, db: DB):
    return db.scalars(select(ProjectVersion).where(ProjectVersion.project_id == project.id).order_by(ProjectVersion.number.desc())).all()


@router.post("/versions", response_model=s.VersionOut, status_code=201)
def save_version(body: s.VersionIn, project: WriteProject, user: CurrentUser, db: DB):
    version = history.create_version(db, project, user.id, body.label, "Saved by hand.")
    db.commit()
    return version


def _version(db, project: Project, number: int) -> ProjectVersion:
    row = db.scalar(select(ProjectVersion).where(ProjectVersion.project_id == project.id, ProjectVersion.number == number))
    if not row:
        raise not_found("Version")
    return row


@router.get("/versions/compare")
def compare(project: ReadProject, db: DB, before: int, after: int) -> dict:
    return history.diff_versions(_version(db, project, before).snapshot, _version(db, project, after).snapshot)


@router.get("/versions/{number}", response_model=s.VersionDetail)
def get_version(number: int, project: ReadProject, db: DB):
    return _version(db, project, number)


@router.get("/activity", response_model=list[s.ActivityOut])
def activity(project: ReadProject, db: DB):
    return db.scalars(select(ActivityEvent).where(ActivityEvent.project_id == project.id)
                      .order_by(ActivityEvent.created_at.desc()).limit(200)).all()


@router.get("/approvals", response_model=list[s.ApprovalOut])
def approvals(project: ReadProject, db: DB):
    return db.scalars(select(ApprovalRecord).where(ApprovalRecord.project_id == project.id)
                      .order_by(ApprovalRecord.created_at.desc()).limit(200)).all()


@router.get("/export.pdf", response_class=Response, responses={200: {"content": {"application/pdf": {}}}})
def export_pdf(project: ReadProject, db: DB, open_items: bool = True, risks: bool = True, changes: bool = True):
    """The project specification. Simulated conversations are never included."""
    data = build_pdf(db, project, open_items=open_items, risks=risks, changes=changes)
    slug = re.sub(r"[^a-z0-9]+", "-", project.name.lower()).strip("-") or "project"
    return Response(data, media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="{slug}-specification.pdf"', "Cache-Control": "no-store"})
