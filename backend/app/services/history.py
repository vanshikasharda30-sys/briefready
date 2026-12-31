"""Activity log, approval records and immutable project versions."""

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    ActivityEvent,
    ApprovalRecord,
    Dependency,
    GraphNode,
    Project,
    ProjectVersion,
    Requirement,
)


def log_event(db: Session, project: Project, user_id: uuid.UUID | None, kind: str, message: str, **detail) -> None:
    db.add(ActivityEvent(project_id=project.id, user_id=user_id, kind=kind, message=message, detail=detail))


def record_approval(
    db: Session, project: Project, user_id: uuid.UUID | None, entity_type: str, entity_id: uuid.UUID,
    label: str, before: str, after: str, note: str = "",
) -> None:
    db.add(ApprovalRecord(
        project_id=project.id, user_id=user_id, entity_type=entity_type, entity_id=entity_id,
        entity_label=label[:240], from_status=before, to_status=after, note=note))


def take_snapshot(db: Session, project: Project) -> dict:
    reqs = db.scalars(select(Requirement).where(Requirement.project_id == project.id).order_by(Requirement.ref)).all()
    nodes = db.scalars(select(GraphNode).where(GraphNode.project_id == project.id).order_by(GraphNode.key)).all()
    deps = db.scalars(select(Dependency).where(Dependency.project_id == project.id)).all()
    key = {n.id: n.key for n in nodes}
    return {
        "requirements": [
            {"ref": r.ref, "title": r.title, "description": r.description, "category": r.category,
             "approval_status": r.approval_status, "excluded": r.excluded, "quotes": [s.quote for s in r.sources]}
            for r in reqs],
        "nodes": [
            {"key": n.key, "label": n.label, "group": n.group, "status": n.status,
             "needs_review": n.needs_review, "x": n.x, "y": n.y} for n in nodes],
        "edges": sorted(
            ({"source": key[d.source_id], "target": key[d.target_id], "kind": d.kind} for d in deps),
            key=lambda e: (e["source"], e["target"])),
    }


def create_version(
    db: Session, project: Project, user_id: uuid.UUID | None, label: str, summary: str = "",
    proposal_id: uuid.UUID | None = None,
) -> ProjectVersion:
    db.flush()
    last = db.scalar(select(func.max(ProjectVersion.number)).where(ProjectVersion.project_id == project.id)) or 0
    version = ProjectVersion(
        project_id=project.id, number=last + 1, label=label[:160], summary=summary,
        snapshot=take_snapshot(db, project), created_by=user_id, proposal_id=proposal_id)
    db.add(version)
    log_event(db, project, user_id, "version", f"Saved version {last + 1}: {label}", number=last + 1)
    db.flush()
    return version


def diff_versions(old: dict, new: dict) -> dict:
    def compare(kind: str, key: str, fields: tuple[str, ...]) -> dict:
        a, b = ({i[key]: i for i in snap[kind]} for snap in (old, new))
        name = "title" if kind == "requirements" else "label"
        changed = []
        for k in sorted(a.keys() & b.keys()):
            fields_changed = [{"field": f, "before": a[k][f], "after": b[k][f]} for f in fields if a[k][f] != b[k][f]]
            if fields_changed:
                changed.append({"key": k, "name": b[k][name], "changes": fields_changed})
        return {
            "added": [{"key": k, "name": b[k][name]} for k in sorted(b.keys() - a.keys())],
            "removed": [{"key": k, "name": a[k][name]} for k in sorted(a.keys() - b.keys())],
            "changed": changed,
        }

    def edges(snap: dict) -> set[tuple[str, str]]:
        return {(e["source"], e["target"]) for e in snap["edges"]}

    labels = {n["key"]: n["label"] for snap in (old, new) for n in snap["nodes"]}

    def named(pairs) -> list[str]:
        return [f"{labels[s]} depends on {labels[t]}" for s, t in sorted(pairs)]

    return {
        "requirements": compare("requirements", "ref", ("title", "description", "category", "approval_status")),
        "components": compare("nodes", "key", ("label", "status", "needs_review")),
        "dependencies": {"added": named(edges(new) - edges(old)), "removed": named(edges(old) - edges(new))},
    }
