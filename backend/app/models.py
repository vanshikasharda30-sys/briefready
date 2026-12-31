"""Relational schema.

Five kinds of information are kept in separate places on purpose:

1. Original client information   -> client_messages
2. Actual client responses       -> client_responses
3. AI-generated suggestions      -> requirements/graph_nodes with origin = 'ai_suggestion', risks
4. AI simulator output           -> simulator_sessions / simulator_messages
5. Approved project requirements -> requirements with approval_status = 'approved'

requirement_sources can only point at (1) or (2). There is no column that could
reference a simulator message, so simulated text cannot become evidence.
"""

import uuid
from datetime import UTC, datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


def now() -> datetime:
    return datetime.now(UTC)


def one_of(column: str, *values: str) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


CATEGORIES = ("confirmed", "unclear", "missing", "contradiction")
CONFIDENCE = ("high", "medium", "low")
APPROVAL = ("pending", "approved", "rejected")
SEVERITY = ("low", "medium", "high", "critical")
RISK_STATUS = ("open", "tracking", "resolved", "dismissed")


class Id:
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)


class Created:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class Updated(Created):
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now, onupdate=now
    )


def project_fk() -> Mapped[uuid.UUID]:
    return mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)


class User(Id, Updated, Base):
    __tablename__ = "users"
    email: Mapped[str] = mapped_column(String(320), unique=True)
    name: Mapped[str] = mapped_column(String(120))
    password_hash: Mapped[str | None] = mapped_column(String(255))
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AuthSession(Id, Created, Base):
    __tablename__ = "auth_sessions"
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Project(Id, Updated, Base):
    __tablename__ = "projects"
    owner_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(160))
    client_name: Mapped[str] = mapped_column(String(160), default="")
    project_type: Mapped[str] = mapped_column(String(40), default="general")
    is_sample: Mapped[bool] = mapped_column(Boolean, default=False)
    ai_consent: Mapped[bool] = mapped_column(Boolean, default=False)
    analysis_engine: Mapped[str] = mapped_column(String(80), default="")
    analysis_notice: Mapped[str] = mapped_column(Text, default="")
    # Bumped whenever requirements or the map change; change proposals pin it.
    revision: Mapped[int] = mapped_column(Integer, default=0)
    map_generated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ClientMessage(Id, Created, Base):
    __tablename__ = "client_messages"
    __table_args__ = (CheckConstraint(one_of("kind", "original", "follow_up"), name="kind_valid"),)
    project_id: Mapped[uuid.UUID] = project_fk()
    kind: Mapped[str] = mapped_column(String(20), default="original")
    body: Mapped[str] = mapped_column(Text)
    injection_flags: Mapped[list] = mapped_column(JSONB, default=list)


class Requirement(Id, Updated, Base):
    __tablename__ = "requirements"
    __table_args__ = (
        UniqueConstraint("project_id", "ref", name="uq_requirement_ref"),
        CheckConstraint(one_of("category", *CATEGORIES), name="category_valid"),
        CheckConstraint(one_of("confidence", *CONFIDENCE), name="confidence_valid"),
        CheckConstraint(one_of("approval_status", *APPROVAL), name="approval_valid"),
        CheckConstraint(
            one_of("origin", "client_message", "client_response", "ai_suggestion", "user"),
            name="origin_valid",
        ),
        # The critical rule, enforced by the database too: only confirmed items are approvable.
        CheckConstraint(
            "approval_status <> 'approved' OR category = 'confirmed'", name="approved_is_confirmed"
        ),
    )
    project_id: Mapped[uuid.UUID] = project_fk()
    ref: Mapped[str] = mapped_column(String(12))
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default="")
    category: Mapped[str] = mapped_column(String(20))
    confidence: Mapped[str] = mapped_column(String(10), default="medium")
    risk: Mapped[str] = mapped_column(Text, default="")
    question: Mapped[str] = mapped_column(Text, default="")
    approval_status: Mapped[str] = mapped_column(String(10), default="pending")
    origin: Mapped[str] = mapped_column(String(20))
    capability: Mapped[str | None] = mapped_column(String(60))
    # True when the client explicitly said the capability is NOT wanted.
    excluded: Mapped[bool] = mapped_column(Boolean, default=False)
    is_scope_change: Mapped[bool] = mapped_column(Boolean, default=False)
    note: Mapped[str] = mapped_column(Text, default="")
    sources: Mapped[list["RequirementSource"]] = relationship(
        cascade="all, delete-orphan",
        order_by="RequirementSource.created_at",
        back_populates="requirement",
    )


class ClientResponse(Id, Created, Base):
    """An answer the real client gave, typed in by the user."""

    __tablename__ = "client_responses"
    project_id: Mapped[uuid.UUID] = project_fk()
    requirement_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("requirements.id", ondelete="SET NULL")
    )
    question: Mapped[str] = mapped_column(Text, default="")
    answer: Mapped[str] = mapped_column(Text)
    channel: Mapped[str] = mapped_column(String(40), default="other")
    is_sample: Mapped[bool] = mapped_column(Boolean, default=False)


class RequirementSource(Id, Created, Base):
    __tablename__ = "requirement_sources"
    __table_args__ = (
        CheckConstraint("(message_id IS NULL) <> (response_id IS NULL)", name="one_real_source"),
        CheckConstraint("length(quote) > 0", name="quote_not_empty"),
    )
    requirement_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("requirements.id", ondelete="CASCADE"), index=True
    )
    message_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("client_messages.id", ondelete="CASCADE")
    )
    response_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("client_responses.id", ondelete="CASCADE")
    )
    quote: Mapped[str] = mapped_column(Text)
    start: Mapped[int] = mapped_column(Integer)
    end: Mapped[int] = mapped_column(Integer)
    # Kept for the record, but an applied change replaced what the client said here.
    superseded: Mapped[bool] = mapped_column(Boolean, default=False)
    requirement: Mapped[Requirement] = relationship(back_populates="sources")
    message: Mapped[ClientMessage | None] = relationship()
    response: Mapped[ClientResponse | None] = relationship()


class GraphNode(Id, Updated, Base):
    __tablename__ = "graph_nodes"
    __table_args__ = (
        UniqueConstraint("project_id", "key", name="uq_node_key"),
        CheckConstraint(
            one_of(
                "status", "confirmed", "pending", "unclear", "missing", "contradiction", "suggested",
                "obsolete",
            ),
            name="node_status_valid",
        ),
        CheckConstraint(one_of("origin", "requirement", "ai_suggestion", "user", "change")),
    )
    project_id: Mapped[uuid.UUID] = project_fk()
    key: Mapped[str] = mapped_column(String(80))
    label: Mapped[str] = mapped_column(String(120))
    group: Mapped[str] = mapped_column(String(60))
    description: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(20), default="suggested")
    needs_review: Mapped[bool] = mapped_column(Boolean, default=False)
    review_reason: Mapped[str] = mapped_column(Text, default="")
    origin: Mapped[str] = mapped_column(String(20))
    requirement_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("requirements.id", ondelete="SET NULL")
    )
    x: Mapped[float] = mapped_column(Float, default=0)
    y: Mapped[float] = mapped_column(Float, default=0)


class Dependency(Id, Created, Base):
    """source depends on target."""

    __tablename__ = "dependencies"
    __table_args__ = (
        UniqueConstraint("source_id", "target_id", name="uq_dependency"),
        CheckConstraint("source_id <> target_id", name="no_self_dependency"),
        CheckConstraint(one_of("kind", "requires", "uses"), name="dependency_kind_valid"),
        CheckConstraint(one_of("origin", "catalog", "user", "change")),
    )
    project_id: Mapped[uuid.UUID] = project_fk()
    source_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("graph_nodes.id", ondelete="CASCADE"), index=True
    )
    target_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("graph_nodes.id", ondelete="CASCADE"), index=True
    )
    kind: Mapped[str] = mapped_column(String(10), default="uses")
    origin: Mapped[str] = mapped_column(String(20), default="catalog")


class SimulatorSession(Id, Created, Base):
    __tablename__ = "simulator_sessions"
    project_id: Mapped[uuid.UUID] = project_fk()
    engine: Mapped[str] = mapped_column(String(80))
    notice: Mapped[str] = mapped_column(Text, default="")
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    report: Mapped[dict | None] = mapped_column(JSONB)
    messages: Mapped[list["SimulatorMessage"]] = relationship(
        cascade="all, delete-orphan", order_by="SimulatorMessage.position"
    )


class SimulatorMessage(Id, Created, Base):
    __tablename__ = "simulator_messages"
    __table_args__ = (
        CheckConstraint(one_of("role", "developer", "client"), name="role_valid"),
        CheckConstraint("label = 'SIMULATED'", name="always_simulated"),
    )
    session_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("simulator_sessions.id", ondelete="CASCADE"), index=True
    )
    position: Mapped[int] = mapped_column(Integer)
    role: Mapped[str] = mapped_column(String(10))
    body: Mapped[str] = mapped_column(Text)
    label: Mapped[str] = mapped_column(String(10), default="SIMULATED")
    # Requirement refs this turn touched, and whether the simulated client was undecided.
    topics: Mapped[list] = mapped_column(JSONB, default=list)


class Risk(Id, Updated, Base):
    __tablename__ = "risks"
    __table_args__ = (
        UniqueConstraint("project_id", "fingerprint", name="uq_risk_fingerprint"),
        CheckConstraint(one_of("severity", *SEVERITY), name="severity_valid"),
        CheckConstraint(one_of("status", *RISK_STATUS), name="risk_status_valid"),
    )
    project_id: Mapped[uuid.UUID] = project_fk()
    fingerprint: Mapped[str] = mapped_column(String(160))
    kind: Mapped[str] = mapped_column(String(40))
    title: Mapped[str] = mapped_column(String(200))
    severity: Mapped[str] = mapped_column(String(10))
    source_text: Mapped[str] = mapped_column(Text, default="")
    source_label: Mapped[str] = mapped_column(String(120), default="")
    why: Mapped[str] = mapped_column(Text)
    consequence: Mapped[str] = mapped_column(Text)
    question: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(10), default="open")
    resolution_note: Mapped[str] = mapped_column(Text, default="")
    # The detector no longer sees the condition. The user still decides whether to resolve.
    cleared: Mapped[bool] = mapped_column(Boolean, default=False)
    engine: Mapped[str] = mapped_column(String(80), default="rules")
    requirement_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("requirements.id", ondelete="SET NULL")
    )


class ChangeProposal(Id, Updated, Base):
    __tablename__ = "change_proposals"
    __table_args__ = (
        CheckConstraint(one_of("status", "draft", "applied", "rejected"), name="change_status_valid"),
        CheckConstraint(
            "status <> 'applied' OR response_id IS NOT NULL", name="applied_needs_client_evidence"
        ),
    )
    project_id: Mapped[uuid.UUID] = project_fk()
    requirement_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("requirements.id", ondelete="CASCADE")
    )
    status: Mapped[str] = mapped_column(String(10), default="draft")
    old_title: Mapped[str] = mapped_column(String(200))
    old_text: Mapped[str] = mapped_column(Text)
    new_title: Mapped[str] = mapped_column(String(200))
    new_text: Mapped[str] = mapped_column(Text)
    base_revision: Mapped[int] = mapped_column(Integer)
    # The real client statement behind this change. NULL means "what-if": can be analysed, not applied.
    response_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("client_responses.id")
    )
    new_edges: Mapped[list] = mapped_column(JSONB, default=list)
    risk_changes: Mapped[dict] = mapped_column(JSONB, default=dict)
    explanation: Mapped[str] = mapped_column(Text, default="")
    ai_suggestions: Mapped[list] = mapped_column(JSONB, default=list)
    engine: Mapped[str] = mapped_column(String(80), default="rules")
    notice: Mapped[str] = mapped_column(Text, default="")
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    impacts: Mapped[list["ChangeImpact"]] = relationship(
        cascade="all, delete-orphan", order_by="ChangeImpact.position"
    )


class ChangeImpact(Id, Base):
    __tablename__ = "change_impacts"
    __table_args__ = (
        CheckConstraint(one_of("reach", "changed", "direct", "indirect", "new"), name="reach_valid"),
    )
    proposal_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("change_proposals.id", ondelete="CASCADE"), index=True
    )
    node_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("graph_nodes.id", ondelete="SET NULL")
    )
    position: Mapped[int] = mapped_column(Integer)
    key: Mapped[str] = mapped_column(String(80))
    label: Mapped[str] = mapped_column(String(120))
    group: Mapped[str] = mapped_column(String(60))
    reach: Mapped[str] = mapped_column(String(10))
    obsolete: Mapped[bool] = mapped_column(Boolean, default=False)
    depth: Mapped[int] = mapped_column(Integer, default=0)
    path: Mapped[list] = mapped_column(JSONB, default=list)
    reason: Mapped[str] = mapped_column(Text)
    accepted: Mapped[bool] = mapped_column(Boolean, default=True)


class ProjectVersion(Id, Created, Base):
    __tablename__ = "project_versions"
    __table_args__ = (UniqueConstraint("project_id", "number", name="uq_version_number"),)
    project_id: Mapped[uuid.UUID] = project_fk()
    number: Mapped[int] = mapped_column(Integer)
    label: Mapped[str] = mapped_column(String(160))
    summary: Mapped[str] = mapped_column(Text, default="")
    snapshot: Mapped[dict] = mapped_column(JSONB)
    proposal_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("change_proposals.id", ondelete="SET NULL")
    )
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )


class ApprovalRecord(Id, Created, Base):
    __tablename__ = "approval_records"
    project_id: Mapped[uuid.UUID] = project_fk()
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    entity_type: Mapped[str] = mapped_column(String(20))
    entity_id: Mapped[uuid.UUID] = mapped_column()
    entity_label: Mapped[str] = mapped_column(String(240))
    from_status: Mapped[str] = mapped_column(String(20))
    to_status: Mapped[str] = mapped_column(String(20))
    note: Mapped[str] = mapped_column(Text, default="")


class ActivityEvent(Id, Created, Base):
    """Append-only change history."""

    __tablename__ = "activity_events"
    __table_args__ = (Index("ix_activity_project_created", "project_id", "created_at"),)
    project_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"))
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    kind: Mapped[str] = mapped_column(String(40))
    message: Mapped[str] = mapped_column(Text)
    detail: Mapped[dict] = mapped_column(JSONB, default=dict)
