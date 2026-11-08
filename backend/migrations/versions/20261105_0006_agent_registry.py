"""Create the Stage 5.1 Agent Registry schema.

Revision ID: 0006_agent_registry
Revises: 0005_tenant_rls_grants
Create Date: 2026-11-05

This migration intentionally creates no RLS policies and no eaos_app grants.
Stage 5.2 owns the Agent RLS/privilege boundary. The trigger protects fields
that must never change after creation.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0006_agent_registry"
down_revision: str | None = "0005_tenant_rls_grants"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

STATUS_CHECK = "status_allowed"
TYPE_CHECK = "agent_type_allowed"
RISK_CHECK = "risk_level_allowed"
REVISION_CHECK = "revision_positive"
ARCHIVED_CHECK = "archived_metadata_consistent"
CONFIG_OBJECT_CHECK = "configuration_object"
CONFIG_SCHEMA_VERSION_CHECK = "configuration_schema_version"
CONFIG_SCHEMA_VERSION_TYPE_CHECK = "configuration_schema_version_type"
CONFIG_KEYS_CHECK = "configuration_allowed_top_level"
CONFIG_SIZE_CHECK = "configuration_max_bytes"
SLUG_CHECK = "slug_format"
TENANT_SLUG_UNIQUE = "uq_agents_tenant_slug"
TENANT_ID_UNIQUE = "uq_agents_tenant_id"
IMMUTABLE_FUNCTION = "prevent_agent_immutable_changes"
IMMUTABLE_TRIGGER = "agents_immutable_fields"
EVENT_TENANT_AGENT_FK = "fk_agent_events_agent_tenant"
EVENT_ACTOR_FK = "fk_agent_events_actor_user"
EVENT_ACTION_CHECK = "action_allowed"
EVENT_FROM_STATUS_CHECK = "from_status_allowed"
EVENT_TO_STATUS_CHECK = "to_status_allowed"
EVENT_REVISION_CHECK = "revision_positive"
EVENT_METADATA_OBJECT_CHECK = "metadata_object"
EVENT_METADATA_SIZE_CHECK = "metadata_max_bytes"
EVENT_REASON_LENGTH_CHECK = "reason_max_length"
EVENT_REQUEST_ID_CHECK = "request_id_nonempty"
EVENT_REVISION_UNIQUE = "uq_agent_events_tenant_agent_revision"


def upgrade() -> None:
    op.create_table(
        "agents",
        sa.Column("id", sa.Uuid(), nullable=False, server_default=sa.text("gen_random_uuid()")),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column("slug", sa.String(length=80), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("agent_type", sa.String(length=32), nullable=False),
        sa.Column(
            "status", sa.String(length=16), nullable=False, server_default=sa.text("'draft'")
        ),
        sa.Column("risk_level", sa.String(length=16), nullable=False),
        sa.Column(
            "configuration",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column("revision", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.Column("created_by", sa.Uuid(), nullable=False),
        sa.Column("updated_by", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("archived_by", sa.Uuid(), nullable=True),
        sa.ForeignKeyConstraint(
            ["tenant_id"],
            ["tenants.id"],
            name="fk_agents_tenant_id_tenants",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
            name="fk_agents_created_by_users",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["updated_by"],
            ["users.id"],
            name="fk_agents_updated_by_users",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["archived_by"],
            ["users.id"],
            name="fk_agents_archived_by_users",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_agents"),
        sa.UniqueConstraint("tenant_id", "slug", name=TENANT_SLUG_UNIQUE),
        sa.UniqueConstraint("tenant_id", "id", name=TENANT_ID_UNIQUE),
        sa.CheckConstraint(
            "status IN ('draft','active','disabled','archived')",
            name=STATUS_CHECK,
        ),
        sa.CheckConstraint(
            "agent_type IN ('assistant','workflow','integration')",
            name=TYPE_CHECK,
        ),
        sa.CheckConstraint(
            "risk_level IN ('low','medium','high')",
            name=RISK_CHECK,
        ),
        sa.CheckConstraint("revision > 0", name=REVISION_CHECK),
        sa.CheckConstraint(
            "((status = 'archived' AND archived_at IS NOT NULL AND archived_by IS NOT NULL) OR "
            "(status <> 'archived' AND archived_at IS NULL AND archived_by IS NULL))",
            name=ARCHIVED_CHECK,
        ),
        sa.CheckConstraint(
            "jsonb_typeof(configuration) = 'object'",
            name=CONFIG_OBJECT_CHECK,
        ),
        sa.CheckConstraint(
            "configuration ? 'schema_version'",
            name=CONFIG_SCHEMA_VERSION_CHECK,
        ),
        sa.CheckConstraint(
            "jsonb_typeof(configuration->'schema_version') = 'number'",
            name=CONFIG_SCHEMA_VERSION_TYPE_CHECK,
        ),
        sa.CheckConstraint(
            "(configuration - 'schema_version' - 'tags' - 'declared_tools') = '{}'::jsonb",
            name=CONFIG_KEYS_CHECK,
        ),
        sa.CheckConstraint(
            "octet_length(configuration::text) <= 65536",
            name=CONFIG_SIZE_CHECK,
        ),
        sa.CheckConstraint(
            "slug ~ '^[a-z0-9]+(?:-[a-z0-9]+)*$'",
            name=SLUG_CHECK,
        ),
    )
    op.create_index("ix_agents_tenant_status", "agents", ["tenant_id", "status"])
    op.create_index(
        "ix_agents_tenant_updated_at",
        "agents",
        ["tenant_id", "updated_at"],
    )
    op.create_index(
        "ix_agents_tenant_type_status",
        "agents",
        ["tenant_id", "agent_type", "status"],
    )
    op.create_index(
        "ix_agents_tenant_created_by",
        "agents",
        ["tenant_id", "created_by"],
    )

    op.create_table(
        "agent_events",
        sa.Column("id", sa.Uuid(), nullable=False, server_default=sa.text("gen_random_uuid()")),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column("agent_id", sa.Uuid(), nullable=False),
        sa.Column("actor_user_id", sa.Uuid(), nullable=False),
        sa.Column("action", sa.String(length=32), nullable=False),
        sa.Column("from_status", sa.String(length=16), nullable=True),
        sa.Column("to_status", sa.String(length=16), nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("request_id", sa.String(length=128), nullable=False),
        sa.Column(
            "occurred_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "metadata",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"],
            ["tenants.id"],
            name="fk_agent_events_tenant_id_tenants",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "agent_id"],
            ["agents.tenant_id", "agents.id"],
            name=EVENT_TENANT_AGENT_FK,
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["actor_user_id"],
            ["users.id"],
            name=EVENT_ACTOR_FK,
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_agent_events"),
        sa.UniqueConstraint(
            "tenant_id",
            "agent_id",
            "revision",
            name=EVENT_REVISION_UNIQUE,
        ),
        sa.CheckConstraint(
            "action IN ('created','updated','activated','disabled','archived','restored')",
            name=EVENT_ACTION_CHECK,
        ),
        sa.CheckConstraint(
            "from_status IS NULL OR from_status IN ('draft','active','disabled','archived')",
            name=EVENT_FROM_STATUS_CHECK,
        ),
        sa.CheckConstraint(
            "to_status IS NULL OR to_status IN ('draft','active','disabled','archived')",
            name=EVENT_TO_STATUS_CHECK,
        ),
        sa.CheckConstraint("revision > 0", name=EVENT_REVISION_CHECK),
        sa.CheckConstraint(
            "jsonb_typeof(metadata) = 'object'",
            name=EVENT_METADATA_OBJECT_CHECK,
        ),
        sa.CheckConstraint(
            "octet_length(metadata::text) <= 65536",
            name=EVENT_METADATA_SIZE_CHECK,
        ),
        sa.CheckConstraint(
            "reason IS NULL OR char_length(reason) <= 1000",
            name=EVENT_REASON_LENGTH_CHECK,
        ),
        sa.CheckConstraint(
            "char_length(request_id) > 0",
            name=EVENT_REQUEST_ID_CHECK,
        ),
    )
    op.create_index(
        "ix_agent_events_tenant_agent_occurred",
        "agent_events",
        ["tenant_id", "agent_id", "occurred_at"],
    )
    op.create_index(
        "ix_agent_events_tenant_occurred",
        "agent_events",
        ["tenant_id", "occurred_at"],
    )

    op.execute(
        f"""
        CREATE FUNCTION {IMMUTABLE_FUNCTION}()
        RETURNS trigger
        LANGUAGE plpgsql
        AS $$
        BEGIN
          IF NEW.id IS DISTINCT FROM OLD.id
             OR NEW.tenant_id IS DISTINCT FROM OLD.tenant_id
             OR NEW.slug IS DISTINCT FROM OLD.slug
             OR NEW.created_by IS DISTINCT FROM OLD.created_by
             OR NEW.created_at IS DISTINCT FROM OLD.created_at THEN
            RAISE EXCEPTION 'agents immutable fields cannot be changed'
              USING ERRCODE = '23514';
          END IF;
          RETURN NEW;
        END;
        $$;
        """
    )
    op.execute(
        f"""
        CREATE TRIGGER {IMMUTABLE_TRIGGER}
        BEFORE UPDATE ON agents
        FOR EACH ROW
        EXECUTE FUNCTION {IMMUTABLE_FUNCTION}();
        """
    )


def downgrade() -> None:
    bind = op.get_bind()
    agent_count = bind.scalar(sa.text("SELECT count(*) FROM agents"))
    event_count = bind.scalar(sa.text("SELECT count(*) FROM agent_events"))
    if agent_count or event_count:
        raise RuntimeError(
            "Refusing Stage 5.1 downgrade: agent or event data exists. "
            "Preserve a controlled backup and migrate the data before downgrading."
        )

    op.execute(f"DROP TRIGGER IF EXISTS {IMMUTABLE_TRIGGER} ON agents")
    op.execute(f"DROP FUNCTION IF EXISTS {IMMUTABLE_FUNCTION}()")
    op.drop_table("agent_events")
    op.drop_table("agents")
