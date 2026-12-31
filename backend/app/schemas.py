"""Request and response bodies."""

import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, EmailStr, Field, StringConstraints

from app.engine.schemas import Level


def _clean(v):
    # PostgreSQL text cannot hold NUL bytes.
    return v.replace("\x00", "") if isinstance(v, str) else v


def Text(max_length: int, min_length: int = 1):
    return Annotated[str, BeforeValidator(_clean), StringConstraints(strip_whitespace=True, min_length=min_length, max_length=max_length)]


Name = Text(120)
Title = Text(200)
Note = Text(1000, 0)
Statement = Text(4000)
Channel = Literal["call", "email", "chat", "meeting", "other"]


class In(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Out(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# --- Auth ---
class SignupIn(In):
    name: Name
    email: EmailStr
    password: Annotated[str, StringConstraints(min_length=10, max_length=200)]


class LoginIn(In):
    email: EmailStr
    password: Annotated[str, StringConstraints(min_length=1, max_length=200)]


class ProfileIn(In):
    name: Name


class PasswordIn(In):
    current_password: Annotated[str, StringConstraints(min_length=1, max_length=200)]
    new_password: Annotated[str, StringConstraints(min_length=10, max_length=200)]


class DeleteAccountIn(In):
    password: Annotated[str, StringConstraints(max_length=200)] = ""


class UserOut(Out):
    id: uuid.UUID
    name: str
    email: str
    is_demo: bool
    expires_at: datetime | None


class AIStatus(BaseModel):
    live_available: bool
    model: str | None
    provider: str | None


# --- Projects ---
class ProjectIn(In):
    name: Text(160)
    client_name: Text(160, 0) = ""
    message: Text(12000, 10)
    ai_consent: bool = False


class ProjectPatch(In):
    name: Text(160) | None = None
    client_name: Text(160, 0) | None = None
    ai_consent: bool | None = None


class Counts(BaseModel):
    requirements: int = 0
    pending: int = 0
    approved: int = 0
    confirmed: int = 0
    unclear: int = 0
    missing: int = 0
    contradiction: int = 0
    open_risks: int = 0


class ProjectOut(Out):
    id: uuid.UUID
    name: str
    client_name: str
    project_type: str
    is_sample: bool
    ai_consent: bool
    analysis_engine: str
    analysis_notice: str
    revision: int
    map_generated_at: datetime | None
    created_at: datetime
    updated_at: datetime
    counts: Counts = Counts()
    answers: int = 0
    simulations: int = 0
    draft_changes: int = 0
    applied_changes: int = 0
    versions: int = 0


class ActivityOut(Out):
    id: uuid.UUID
    project_id: uuid.UUID
    kind: str
    message: str
    created_at: datetime
    project_name: str = ""


class DashboardOut(BaseModel):
    total_projects: int
    pending_approvals: int
    confirmed_requirements: int
    unresolved_risks: int
    projects: list[ProjectOut]
    activity: list[ActivityOut]


class MessageOut(Out):
    id: uuid.UUID
    kind: str
    body: str
    injection_flags: list[str]
    created_at: datetime


class FollowUpIn(In):
    text: Text(12000, 5)


# --- Requirements ---
class SourceOut(Out):
    id: uuid.UUID
    kind: Literal["message", "response"]
    document_id: uuid.UUID
    quote: str
    start: int
    end: int
    question: str = ""
    is_sample: bool = False
    superseded: bool = False


class RequirementOut(Out):
    id: uuid.UUID
    ref: str
    title: str
    description: str
    category: str
    confidence: str
    risk: str
    question: str
    approval_status: str
    origin: str
    capability: str | None
    excluded: bool
    is_scope_change: bool
    note: str
    sources: list[SourceOut]
    approvable: bool
    blocked_reason: str | None
    updated_at: datetime


class RequirementIn(In):
    title: Title
    description: Text(2000, 0) = ""
    risk: Text(1000, 0) = ""
    question: Text(1000, 0) = ""
    quote: Text(4000, 0) = Field(default="", description="Words copied from the original client message.")


class RequirementPatch(In):
    title: Title | None = None
    description: Text(2000, 0) | None = None
    category: Literal["confirmed", "unclear", "missing", "contradiction"] | None = None
    confidence: Level | None = None
    risk: Text(1000, 0) | None = None
    question: Text(1000, 0) | None = None


class ApprovalIn(In):
    status: Literal["approved", "rejected", "pending"]
    note: Note = ""


class ResponseIn(In):
    answer: Statement
    question: Text(1000, 0) = ""
    requirement_id: uuid.UUID | None = None
    channel: Channel = "other"
    from_real_client: Literal[True] = Field(description="Must be true: the user states that the real client said this.")


class ResponseOut(Out):
    id: uuid.UUID
    requirement_id: uuid.UUID | None
    question: str
    answer: str
    channel: str
    is_sample: bool
    created_at: datetime


class AbsorbOut(BaseModel):
    added: list[str]
    updated: list[str]
    scope_changes: list[str]


class ResponseResult(BaseModel):
    response: ResponseOut
    result: AbsorbOut


class FollowUpResult(BaseModel):
    message: MessageOut
    result: AbsorbOut


# --- Simulator ---
class SimMessageOut(Out):
    id: uuid.UUID
    role: str
    body: str
    label: str
    topics: list[str]
    created_at: datetime


class SimReportOut(BaseModel):
    addressed: list[str]
    missed: list[str]
    uncertainties: list[str]
    suggested_questions: list[str]
    clarification_message: str


class SimSessionOut(Out):
    id: uuid.UUID
    engine: str
    notice: str
    ended_at: datetime | None
    created_at: datetime
    messages: list[SimMessageOut]
    report: SimReportOut | None


class SimAskIn(In):
    text: Text(2000)


# --- Graph ---
class NodeOut(Out):
    id: uuid.UUID
    key: str
    label: str
    group: str
    description: str
    status: str
    needs_review: bool
    review_reason: str
    origin: str
    requirement_id: uuid.UUID | None
    x: float
    y: float


class EdgeOut(Out):
    id: uuid.UUID
    source_id: uuid.UUID
    target_id: uuid.UUID
    kind: str
    origin: str
    why: str = ""


class GraphOut(BaseModel):
    generated: bool
    nodes: list[NodeOut]
    edges: list[EdgeOut]


class NodeIn(In):
    label: Text(120)
    group: Text(60) = "Other"
    description: Text(1000, 0) = ""
    x: float | None = Field(default=None, ge=-100000, le=100000, allow_inf_nan=False)
    y: float | None = Field(default=None, ge=-100000, le=100000, allow_inf_nan=False)


class NodePatch(In):
    label: Text(120) | None = None
    group: Text(60) | None = None
    description: Text(1000, 0) | None = None
    reviewed: Literal[True] | None = None


class Position(In):
    id: uuid.UUID
    x: float = Field(ge=-100000, le=100000, allow_inf_nan=False)
    y: float = Field(ge=-100000, le=100000, allow_inf_nan=False)


class PositionsIn(In):
    positions: list[Position] = Field(max_length=500)


class EdgeIn(In):
    source_id: uuid.UUID
    target_id: uuid.UUID
    kind: Literal["requires", "uses"] = "uses"


# --- Changes ---
class ChangeIn(In):
    requirement_id: uuid.UUID
    new_text: Statement
    new_title: Text(200, 0) = ""
    from_real_client: bool = Field(default=False, description="False saves a what-if that cannot be applied.")
    channel: Channel = "other"


class ConfirmChangeIn(In):
    statement: Statement
    channel: Channel = "other"
    from_real_client: Literal[True]


class ApplyIn(In):
    accepted: list[uuid.UUID] = Field(max_length=500)
    note: Note = ""


class NoteIn(In):
    note: Note = ""


class ImpactOut(Out):
    id: uuid.UUID
    node_id: uuid.UUID | None
    key: str
    label: str
    group: str
    reach: str
    obsolete: bool
    depth: int
    path: list[str]
    reason: str
    accepted: bool


class PreviewNode(BaseModel):
    key: str
    label: str
    group: str
    status: str
    x: float
    y: float
    reach: str | None = None
    obsolete: bool = False


class PreviewEdge(BaseModel):
    source: str
    target: str
    kind: str
    new: bool = False


class ChangeOut(Out):
    id: uuid.UUID
    requirement_id: uuid.UUID
    requirement_ref: str = ""
    status: str
    old_title: str
    old_text: str
    new_title: str
    new_text: str
    is_what_if: bool
    is_stale: bool
    explanation: str
    engine: str
    notice: str
    risk_changes: dict
    ai_suggestions: list[dict]
    impacts: list[ImpactOut]
    created_at: datetime
    decided_at: datetime | None
    preview_nodes: list[PreviewNode] = []
    preview_edges: list[PreviewEdge] = []


# --- Risks ---
class RiskOut(Out):
    id: uuid.UUID
    kind: str
    title: str
    severity: str
    source_text: str
    source_label: str
    why: str
    consequence: str
    question: str
    status: str
    resolution_note: str
    cleared: bool
    engine: str
    requirement_id: uuid.UUID | None
    updated_at: datetime


class RiskPatch(In):
    status: Literal["open", "tracking", "resolved", "dismissed"]
    note: Note = ""


class RescanOut(BaseModel):
    added: int
    engine: str
    notice: str
    risks: list[RiskOut]


# --- History ---
class VersionOut(Out):
    id: uuid.UUID
    number: int
    label: str
    summary: str
    created_at: datetime
    proposal_id: uuid.UUID | None


class VersionDetail(VersionOut):
    snapshot: dict


class VersionIn(In):
    label: Text(160)


class ApprovalOut(Out):
    id: uuid.UUID
    entity_type: str
    entity_label: str
    from_status: str
    to_status: str
    note: str
    created_at: datetime
