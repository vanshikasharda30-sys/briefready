"""Keeps the project map in step with requirements. Never deletes a component."""

import uuid
from collections import Counter

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.engine.catalog import CAPABILITIES, EDGES, GROUPS, SUGGESTED
from app.engine.impact import Link, Node
from app.models import Dependency, GraphNode, Project, Requirement, now

COLUMN, ROW = 256, 112


def load(db: Session, project_id: uuid.UUID) -> tuple[list[GraphNode], list[Dependency]]:
    nodes = db.scalars(select(GraphNode).where(GraphNode.project_id == project_id).order_by(GraphNode.created_at, GraphNode.key)).all()
    deps = db.scalars(select(Dependency).where(Dependency.project_id == project_id).order_by(Dependency.created_at)).all()
    return list(nodes), list(deps)


def as_engine(nodes: list[GraphNode], deps: list[Dependency]) -> tuple[list[Node], list[Link]]:
    key = {n.id: n.key for n in nodes}
    return (
        [Node(n.key, n.label, n.group, n.status) for n in nodes],
        [Link(key[d.source_id], key[d.target_id], d.kind) for d in deps],
    )


def node_key(req: Requirement) -> str:
    return req.capability or f"req:{req.ref}"


def place(nodes: list[GraphNode], group: str) -> tuple[float, float]:
    """Next free slot in the group's column; a new group gets a column on the right."""
    members = [n for n in nodes if n.group == group]
    if members:
        return min(n.x for n in members), max(n.y for n in members) + ROW
    return (max(n.x for n in nodes) + COLUMN if nodes else 0), 0


def _status_for(reqs: list[Requirement]) -> tuple[str, Requirement] | None:
    """The state a component inherits from the requirements about it."""
    live = [r for r in reqs if r.approval_status != "rejected"]
    for test, status in (
        (lambda r: r.approval_status == "approved" and not r.excluded, "confirmed"),
        (lambda r: r.approval_status == "approved" and r.excluded, "obsolete"),
        (lambda r: r.category == "contradiction", "contradiction"),
        (lambda r: r.category == "confirmed" and not r.excluded, "pending"),
        (lambda r: r.category == "unclear", "unclear"),
        (lambda r: r.category == "missing", "missing"),
    ):
        for r in live:
            if test(r):
                return status, r
    return None


def sync(db: Session, project: Project, fresh: set[str] | None = None) -> None:
    """Create or refresh components from requirements. Does nothing until a map exists."""
    if not project.map_generated_at:
        return
    db.flush()
    fresh = set(fresh or ())
    nodes, deps = load(db, project.id)
    by_key = {n.key: n for n in nodes}
    reqs = db.scalars(select(Requirement).where(Requirement.project_id == project.id).order_by(Requirement.ref)).all()

    grouped: dict[str, list[Requirement]] = {}
    for r in reqs:
        # Items outside the catalog join the map only once they are approved.
        if r.capability or (r.approval_status == "approved" and not r.excluded):
            grouped.setdefault(node_key(r), []).append(r)

    for key, about in grouped.items():
        state = _status_for(about)
        node = by_key.get(key)
        if state is None:
            if node and node.status != "obsolete" and node.origin != "user":
                node.status, node.requirement_id = "suggested", None
            continue
        status, req = state
        if node is None:
            if status == "obsolete" or req.excluded:
                continue
            cap = CAPABILITIES.get(key)
            node = GraphNode(
                project_id=project.id, key=key, label=cap.label if cap else req.title[:120],
                group=cap.group if cap else "Other", origin="requirement",
                description=cap.description if cap else req.description)
            node.x, node.y = place(nodes, node.group)
            db.add(node)
            nodes.append(node)
            by_key[key] = node
            fresh.add(key)
        elif node.status == "obsolete" and (status != "confirmed" or node.requirement_id == req.id):
            continue  # retired on purpose; only a newly approved requirement brings it back
        node.status, node.requirement_id = status, req.id

    # A component that lost its requirement (its capability was changed) is a suggestion again.
    ids = {r.id: r for r in reqs}
    for node in nodes:
        owner = ids.get(node.requirement_id) if node.requirement_id else None
        if owner and node_key(owner) != node.key and node.origin != "user" and node.status != "obsolete" and node.key not in grouped:
            node.status, node.requirement_id = "suggested", None
    connect(db, project, nodes, deps, fresh, "catalog")


def connect(
    db: Session, project: Project, nodes: list[GraphNode], deps: list[Dependency], fresh: set[str], origin: str
) -> None:
    """Add catalog dependencies for new components only, so links a user removed stay removed."""
    db.flush()
    by_key = {n.key: n for n in nodes if n.status != "obsolete"}
    linked = {(d.source_id, d.target_id) for d in deps}
    for e in EDGES:
        s, t = by_key.get(e.source), by_key.get(e.target)
        if s and t and (e.source in fresh or e.target in fresh) and (s.id, t.id) not in linked:
            dep = Dependency(project_id=project.id, source_id=s.id, target_id=t.id, kind=e.kind, origin=origin)
            db.add(dep)
            deps.append(dep)
    db.flush()


def generate(db: Session, project: Project) -> None:
    """First build of the map: requirements plus clearly marked suggestions for this project type."""
    project.map_generated_at = now()
    nodes, _ = load(db, project.id)
    known = {n.key for n in nodes}
    reqs = db.scalars(select(Requirement).where(Requirement.project_id == project.id)).all()
    excluded = {r.capability for r in reqs if r.excluded and r.approval_status != "rejected"}
    wanted = {r.capability for r in reqs if r.capability and not r.excluded and r.approval_status != "rejected"}
    suggested = [k for k in SUGGESTED.get(project.project_type, ()) if k not in excluded]
    order = [k for k in CAPABILITIES if (k in wanted or k in suggested) and k not in known]

    groups = sorted({CAPABILITIES[k].group for k in order}, key=GROUPS.index)
    left = max((n.x for n in nodes), default=-COLUMN) + COLUMN
    column = {g: left + i * COLUMN for i, g in enumerate(groups)}
    rows: Counter = Counter()
    for key in order:
        cap = CAPABILITIES[key]
        db.add(GraphNode(
            project_id=project.id, key=key, label=cap.label, group=cap.group, description=cap.description,
            status="suggested", origin="requirement" if key in wanted else "ai_suggestion",
            x=column[cap.group], y=rows[cap.group] * ROW))
        rows[cap.group] += 1
    sync(db, project, fresh=set(order))
