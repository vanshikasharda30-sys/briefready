import uuid

from fastapi import APIRouter

from app import schemas as s
from app.deps import DB, CurrentUser, ReadProject, WriteProject, in_project
from app.engine.impact import creates_cycle
from app.errors import conflict, invalid
from app.models import Dependency, GraphNode
from app.services import graph, risks, views
from app.services.history import create_version, log_event

router = APIRouter(prefix="/projects/{project_id}/graph", tags=["Project map"])


@router.get("", response_model=s.GraphOut)
def get_graph(project: ReadProject, db: DB):
    return views.project_graph(db, project)


@router.post("/generate", response_model=s.GraphOut)
def generate(project: WriteProject, user: CurrentUser, db: DB):
    """Build the map, or add anything new to it. Existing components are never removed or moved."""
    first = project.map_generated_at is None
    if not first:
        raise conflict("already_generated", "The map already exists and updates itself when requirements change.")
    graph.generate(db, project)
    project.revision += 1
    risks.rescan(db, project)
    log_event(db, project, user.id, "map", "Generated the project map")
    create_version(db, project, user.id, "Project map created", "Components and dependencies built from the requirements.")
    db.commit()
    return views.project_graph(db, project)


@router.post("/nodes", response_model=s.NodeOut, status_code=201)
def add_node(body: s.NodeIn, project: WriteProject, user: CurrentUser, db: DB):
    """A component added by hand is a suggestion until an approved requirement covers it."""
    nodes, _ = graph.load(db, project.id)
    if any(n.label.lower() == body.label.lower() for n in nodes):
        raise conflict("duplicate", f"“{body.label}” is already on the map.")
    x, y = graph.place(nodes, body.group)
    node = GraphNode(project_id=project.id, key=f"user:{uuid.uuid4().hex[:12]}", label=body.label, group=body.group,
        description=body.description, status="suggested", origin="user",
        x=body.x if body.x is not None else x, y=body.y if body.y is not None else y)
    db.add(node)
    _touched(db, project, user, f"Added “{node.label}” to the map")
    return node


@router.patch("/nodes/{node_id}", response_model=s.NodeOut)
def edit_node(node_id: uuid.UUID, body: s.NodePatch, project: WriteProject, user: CurrentUser, db: DB):
    node = in_project(db, GraphNode, project, node_id, "Component")
    fields = body.model_dump(exclude_none=True)
    if fields.pop("reviewed", None):
        node.needs_review, node.review_reason = False, ""
        log_event(db, project, user.id, "map", f"Marked “{node.label}” as reviewed")
    for field, value in fields.items():
        setattr(node, field, value)
    _touched(db, project, user, f"Edited “{node.label}” on the map" if fields else None)
    return node


@router.delete("/nodes/{node_id}", status_code=204)
def delete_node(node_id: uuid.UUID, project: WriteProject, user: CurrentUser, db: DB):
    """Only components added by hand can be removed; the rest are kept for the record."""
    node = in_project(db, GraphNode, project, node_id, "Component")
    if node.origin != "user":
        raise conflict("protected", "This component came from a requirement or a suggestion, so it stays on the map.")
    db.delete(node)
    _touched(db, project, user, f"Removed “{node.label}” from the map")


@router.put("/positions", status_code=204)
def save_positions(body: s.PositionsIn, project: WriteProject, db: DB):
    nodes = {n.id: n for n in graph.load(db, project.id)[0]}
    for p in body.positions:
        if node := nodes.get(p.id):
            node.x, node.y = p.x, p.y
    db.commit()


@router.post("/edges", response_model=s.EdgeOut, status_code=201)
def add_edge(body: s.EdgeIn, project: WriteProject, user: CurrentUser, db: DB):
    """source depends on target."""
    source = in_project(db, GraphNode, project, body.source_id, "Component")
    target = in_project(db, GraphNode, project, body.target_id, "Component")
    nodes, deps = graph.load(db, project.id)
    if any(d.source_id == source.id and d.target_id == target.id for d in deps):
        raise conflict("duplicate", f"{source.label} already depends on {target.label}.")
    if creates_cycle(graph.as_engine(nodes, deps)[1], source.key, target.key):
        raise invalid("cycle", f"{target.label} already depends on {source.label}, so this would be circular.")
    dep = Dependency(project_id=project.id, source_id=source.id, target_id=target.id, kind=body.kind, origin="user")
    db.add(dep)
    _touched(db, project, user, f"Linked: {source.label} depends on {target.label}")
    return dep


@router.delete("/edges/{edge_id}", status_code=204)
def delete_edge(edge_id: uuid.UUID, project: WriteProject, user: CurrentUser, db: DB):
    dep = in_project(db, Dependency, project, edge_id, "Dependency")
    source, target = db.get(GraphNode, dep.source_id), db.get(GraphNode, dep.target_id)
    db.delete(dep)
    _touched(db, project, user, f"Unlinked: {source.label} no longer depends on {target.label}")


def _touched(db, project, user, message: str | None) -> None:
    if message:
        project.revision += 1
        log_event(db, project, user.id, "map", message)
    db.flush()
    risks.rescan(db, project)
    db.commit()
