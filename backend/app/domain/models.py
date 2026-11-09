from __future__ import annotations

import uuid
from datetime import datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    MetaData,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


class TenantStatus(StrEnum):
    ACTIVE = "active"
    SUSPENDED = "suspended"


class MembershipRole(StrEnum):
    OWNER = "owner"
    ADMIN = "admin"
    OPERATOR = "operator"
    AUDITOR = "auditor"
    VIEWER = "viewer"


class MembershipStatus(StrEnum):
    ACTIVE = "active"
    SUSPENDED = "suspended"
    REVOKED = "revoked"


class AgentType(StrEnum):
    ASSISTANT = "assistant"
    WORKFLOW = "workflow"
    INTEGRATION = "integration"


class AgentStatus(StrEnum):
    DRAFT = "draft"
    ACTIVE = "active"
    DISABLED = "disabled"
    ARCHIVED = "archived"


class AgentRiskLevel(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class ExecutionStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class AgentAction(StrEnum):
    CREATED = "created"
    UPDATED = "updated"
    ACTIVATED = "activated"
    DISABLED = "disabled"
    ARCHIVED = "archived"
    RESTORED = "restored"


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )


class Tenant(TimestampMixin, Base):
    __tablename__ = "tenants"
    __table_args__ = (CheckConstraint("status IN ('active', 'suspended')", name="status_allowed"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    slug: Mapped[str] = mapped_column(String(80), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    status: Mapped[TenantStatus] = mapped_column(
        Enum(
            TenantStatus,
            name="tenant_status",
            native_enum=False,
            create_constraint=False,
            values_callable=lambda members: [member.value for member in members],
            length=20,
        ),
        nullable=False,
        default=TenantStatus.ACTIVE,
    )


class User(TimestampMixin, Base):
    __tablename__ = "users"
    __table_args__ = (
        UniqueConstraint(
            "oidc_issuer",
            "oidc_subject",
            name="uq_users_oidc_identity",
        ),
        CheckConstraint(
            "(oidc_issuer IS NULL AND oidc_subject IS NULL) OR "
            "(oidc_issuer IS NOT NULL AND oidc_subject IS NOT NULL)",
            name="oidc_identity_pair",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(320), nullable=False, unique=True)
    display_name: Mapped[str] = mapped_column(String(200), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    oidc_issuer: Mapped[str | None] = mapped_column(String(255), nullable=True)
    oidc_subject: Mapped[str | None] = mapped_column(String(255), nullable=True)


class TenantMembership(TimestampMixin, Base):
    __tablename__ = "tenant_memberships"
    __table_args__ = (
        CheckConstraint(
            "role IN ('owner', 'admin', 'operator', 'auditor', 'viewer')",
            name="role_allowed",
        ),
        CheckConstraint(
            "status IN ('active', 'suspended', 'revoked')",
            name="status_allowed",
        ),
        CheckConstraint(
            "((status = 'revoked' AND revoked_at IS NOT NULL) OR "
            "(status <> 'revoked' AND revoked_at IS NULL AND revoked_by IS NULL))",
            name="revocation_consistent",
        ),
        Index(
            "uq_tenant_memberships_current_tenant_user",
            "tenant_id",
            "user_id",
            unique=True,
            postgresql_where=text("status <> 'revoked'"),
            sqlite_where=text("status <> 'revoked'"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("tenants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    role: Mapped[MembershipRole] = mapped_column(
        Enum(
            MembershipRole,
            name="membership_role",
            native_enum=False,
            create_constraint=False,
            values_callable=lambda members: [member.value for member in members],
            length=20,
        ),
        nullable=False,
    )
    status: Mapped[MembershipStatus] = mapped_column(
        Enum(
            MembershipStatus,
            name="membership_status",
            native_enum=False,
            create_constraint=False,
            values_callable=lambda members: [member.value for member in members],
            length=20,
        ),
        nullable=False,
        default=MembershipStatus.ACTIVE,
        server_default=text("'active'"),
    )
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revoked_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
    )


class Agent(TimestampMixin, Base):
    """Current tenant-owned Agent state. RLS/grants are intentionally absent in Stage 5.1."""

    __tablename__ = "agents"
    __table_args__ = (
        UniqueConstraint("tenant_id", "slug", name="uq_agents_tenant_slug"),
        UniqueConstraint("tenant_id", "id", name="uq_agents_tenant_id"),
        CheckConstraint(
            "status IN ('draft', 'active', 'disabled', 'archived')",
            name="status_allowed",
        ),
        CheckConstraint(
            "agent_type IN ('assistant', 'workflow', 'integration')",
            name="agent_type_allowed",
        ),
        CheckConstraint(
            "risk_level IN ('low', 'medium', 'high')",
            name="risk_level_allowed",
        ),
        CheckConstraint("revision > 0", name="revision_positive"),
        CheckConstraint(
            "((status = 'archived' AND archived_at IS NOT NULL AND archived_by IS NOT NULL) OR "
            "(status <> 'archived' AND archived_at IS NULL AND archived_by IS NULL))",
            name="archived_metadata_consistent",
        ),
        Index("ix_agents_tenant_status", "tenant_id", "status"),
        Index("ix_agents_tenant_updated_at", "tenant_id", "updated_at"),
        Index("ix_agents_tenant_type_status", "tenant_id", "agent_type", "status"),
        Index("ix_agents_tenant_created_by", "tenant_id", "created_by"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("tenants.id", ondelete="RESTRICT"),
        nullable=False,
    )
    slug: Mapped[str] = mapped_column(String(80), nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    agent_type: Mapped[AgentType] = mapped_column(
        Enum(
            AgentType,
            name="agent_type",
            native_enum=False,
            create_constraint=False,
            values_callable=lambda members: [member.value for member in members],
            length=32,
        ),
        nullable=False,
    )
    status: Mapped[AgentStatus] = mapped_column(
        Enum(
            AgentStatus,
            name="agent_status",
            native_enum=False,
            create_constraint=False,
            values_callable=lambda members: [member.value for member in members],
            length=16,
        ),
        nullable=False,
        default=AgentStatus.DRAFT,
        server_default=text("'draft'"),
    )
    risk_level: Mapped[AgentRiskLevel] = mapped_column(
        Enum(
            AgentRiskLevel,
            name="agent_risk_level",
            native_enum=False,
            create_constraint=False,
            values_callable=lambda members: [member.value for member in members],
            length=16,
        ),
        nullable=False,
    )
    configuration: Mapped[dict[str, Any]] = mapped_column(
        JSON().with_variant(JSONB, "postgresql"),
        nullable=False,
    )
    revision: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=1,
        server_default=text("1"),
    )
    created_by: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    updated_by: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    archived_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
    )


class AgentEvent(Base):
    """Append-only Agent event record. RLS/grants are intentionally absent in Stage 5.1."""

    __tablename__ = "agent_events"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "agent_id"],
            ["agents.tenant_id", "agents.id"],
            ondelete="RESTRICT",
            name="fk_agent_events_agent_tenant",
        ),
        UniqueConstraint(
            "tenant_id",
            "agent_id",
            "revision",
            name="uq_agent_events_tenant_agent_revision",
        ),
        CheckConstraint(
            "action IN ('created', 'updated', 'activated', 'disabled', 'archived', 'restored')",
            name="action_allowed",
        ),
        CheckConstraint(
            "from_status IS NULL OR from_status IN ('draft','active','disabled','archived')",
            name="from_status_allowed",
        ),
        CheckConstraint(
            "to_status IS NULL OR to_status IN ('draft','active','disabled','archived')",
            name="to_status_allowed",
        ),
        CheckConstraint("revision > 0", name="revision_positive"),
        Index("ix_agent_events_tenant_agent_occurred", "tenant_id", "agent_id", "occurred_at"),
        Index("ix_agent_events_tenant_occurred", "tenant_id", "occurred_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("tenants.id", ondelete="RESTRICT"),
        nullable=False,
    )
    agent_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    actor_user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    action: Mapped[AgentAction] = mapped_column(
        Enum(
            AgentAction,
            name="agent_action",
            native_enum=False,
            create_constraint=False,
            values_callable=lambda members: [member.value for member in members],
            length=32,
        ),
        nullable=False,
    )
    from_status: Mapped[AgentStatus | None] = mapped_column(
        Enum(
            AgentStatus,
            name="agent_event_from_status",
            native_enum=False,
            create_constraint=False,
            values_callable=lambda members: [member.value for member in members],
            length=16,
        ),
        nullable=True,
    )
    to_status: Mapped[AgentStatus | None] = mapped_column(
        Enum(
            AgentStatus,
            name="agent_event_to_status",
            native_enum=False,
            create_constraint=False,
            values_callable=lambda members: [member.value for member in members],
            length=16,
        ),
        nullable=True,
    )
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    revision: Mapped[int] = mapped_column(Integer, nullable=False)
    request_id: Mapped[str] = mapped_column(String(128), nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    event_metadata: Mapped[dict[str, Any]] = mapped_column(
        "metadata",
        JSON().with_variant(JSONB, "postgresql"),
        nullable=False,
        default=dict,
    )


class ExecutionRun(Base):
    """One persisted deterministic Agent execution.

    input/actor/tenant/agent/revision are immutable after creation. Status,
    output, error, and timestamps are updated by the server-owned execution
    store in separate committed transactions.
    """

    __tablename__ = "execution_runs"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "agent_id"],
            ["agents.tenant_id", "agents.id"],
            ondelete="RESTRICT",
            name="fk_execution_runs_agent_tenant",
        ),
        ForeignKeyConstraint(
            ["actor_user_id"],
            ["users.id"],
            ondelete="RESTRICT",
            name="fk_execution_runs_actor_user",
        ),
        CheckConstraint(
            "status IN ('queued','running','succeeded','failed')",
            name="status_allowed",
        ),
        CheckConstraint("agent_revision > 0", name="agent_revision_positive"),
        CheckConstraint(
            "(status = 'succeeded' AND output IS NOT NULL AND error IS NULL) OR "
            "(status = 'failed' AND error IS NOT NULL AND output IS NULL) OR "
            "(status IN ('queued','running') AND output IS NULL AND error IS NULL)",
            name="terminal_payload_consistent",
        ),
        CheckConstraint(
            "completed_at IS NULL OR started_at IS NOT NULL",
            name="completed_requires_started",
        ),
        CheckConstraint(
            "completed_at IS NULL OR completed_at >= started_at",
            name="completed_after_started",
        ),
        Index(
            "ix_execution_runs_tenant_created",
            "tenant_id",
            "created_at",
        ),
        Index(
            "ix_execution_runs_tenant_agent_created",
            "tenant_id",
            "agent_id",
            "created_at",
        ),
        Index(
            "uq_execution_runs_idempotency",
            "tenant_id",
            "actor_user_id",
            "idempotency_key",
            unique=True,
            postgresql_where=text("idempotency_key IS NOT NULL"),
            sqlite_where=text("idempotency_key IS NOT NULL"),
        ),
        Index("ix_execution_runs_status_created", "status", "created_at"),
        Index("ix_execution_runs_status_started", "status", "started_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("tenants.id", ondelete="RESTRICT"),
        nullable=False,
    )
    agent_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    agent_revision: Mapped[int] = mapped_column(Integer, nullable=False)
    actor_user_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    request_id: Mapped[str] = mapped_column(String(128), nullable=False)
    trace_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    status: Mapped[ExecutionStatus] = mapped_column(
        Enum(
            ExecutionStatus,
            name="execution_status",
            native_enum=False,
            create_constraint=False,
            values_callable=lambda members: [member.value for member in members],
            length=16,
        ),
        nullable=False,
        default=ExecutionStatus.QUEUED,
    )
    input_payload: Mapped[dict[str, Any]] = mapped_column(
        "input",
        JSON().with_variant(JSONB, "postgresql"),
        nullable=False,
    )
    output_payload: Mapped[dict[str, Any] | None] = mapped_column(
        "output",
        JSON().with_variant(JSONB, "postgresql"),
        nullable=True,
    )
    error: Mapped[dict[str, Any] | None] = mapped_column(
        JSON().with_variant(JSONB, "postgresql"),
        nullable=True,
    )
    provider: Mapped[str | None] = mapped_column(String(32), nullable=True)
    model: Mapped[str | None] = mapped_column(String(80), nullable=True)
    provider_request_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    prompt_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    completion_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    total_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    latency_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    provider_dispatched_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    idempotency_key: Mapped[str | None] = mapped_column(String(128), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


def as_dict(entity: Any) -> dict[str, object]:
    """Small helper for diagnostic logging without serializing credentials."""

    return {
        "id": str(getattr(entity, "id", "")),
        "type": type(entity).__name__,
    }
