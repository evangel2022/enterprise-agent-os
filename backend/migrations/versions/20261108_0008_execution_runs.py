"""Create persisted deterministic execution runs and their RLS boundary.

Revision ID: 0008_execution_runs
Revises: 0007_agent_rls_grants
Create Date: 2026-11-08
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0008_execution_runs"
down_revision: str | None = "0007_agent_rls_grants"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

RUN_SELECT = "execution_runs_select"
RUN_INSERT = "execution_runs_insert"
RUN_UPDATE = "execution_runs_update"
RUN_NO_DELETE = "execution_runs_no_delete"

_RUN_PREDICATE = """
    tenant_id = NULLIF(current_setting('eaos.tenant_id', true), '')::uuid
    AND EXISTS (
        SELECT 1
        FROM tenant_memberships AS tm
        WHERE tm.tenant_id = execution_runs.tenant_id
          AND tm.user_id = NULLIF(current_setting('eaos.user_id', true), '')::uuid
          AND tm.status = 'active'
    )
    AND EXISTS (
        SELECT 1
        FROM tenants AS t
        WHERE t.id = execution_runs.tenant_id
          AND t.status = 'active'
    )
"""

_RUN_INSERT_PREDICATE = (
    _RUN_PREDICATE
    + """
    AND actor_user_id = NULLIF(current_setting('eaos.user_id', true), '')::uuid
    AND status = 'queued'
    AND EXISTS (
        SELECT 1
        FROM agents AS a
        WHERE a.id = execution_runs.agent_id
          AND a.tenant_id = execution_runs.tenant_id
    )
"""
)

_RUN_UPDATE_PREDICATE = (
    _RUN_PREDICATE
    + """
    AND actor_user_id = NULLIF(current_setting('eaos.user_id', true), '')::uuid
"""
)


def upgrade() -> None:
    op.create_table(
        "execution_runs",
        sa.Column("id", sa.Uuid(), nullable=False, server_default=sa.text("gen_random_uuid()")),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column("agent_id", sa.Uuid(), nullable=False),
        sa.Column("agent_revision", sa.Integer(), nullable=False),
        sa.Column("actor_user_id", sa.Uuid(), nullable=False),
        sa.Column("request_id", sa.String(length=128), nullable=False),
        sa.Column("trace_id", sa.Uuid(), nullable=False),
        sa.Column(
            "status",
            sa.String(length=16),
            nullable=False,
            server_default=sa.text("'queued'"),
        ),
        sa.Column(
            "input",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column(
            "output",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=True,
        ),
        sa.Column(
            "error",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["tenant_id"],
            ["tenants.id"],
            name="fk_execution_runs_tenant_id_tenants",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "agent_id"],
            ["agents.tenant_id", "agents.id"],
            name="fk_execution_runs_agent_tenant",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["actor_user_id"],
            ["users.id"],
            name="fk_execution_runs_actor_user",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_execution_runs"),
        sa.CheckConstraint(
            "status IN ('queued','running','succeeded','failed')",
            name="status_allowed",
        ),
        sa.CheckConstraint("agent_revision > 0", name="agent_revision_positive"),
        sa.CheckConstraint("jsonb_typeof(input) = 'object'", name="input_object"),
        sa.CheckConstraint(
            "output IS NULL OR jsonb_typeof(output) = 'object'",
            name="output_object",
        ),
        sa.CheckConstraint(
            "error IS NULL OR jsonb_typeof(error) = 'object'",
            name="error_object",
        ),
        sa.CheckConstraint(
            "(status = 'succeeded' AND output IS NOT NULL AND error IS NULL) OR "
            "(status = 'failed' AND error IS NOT NULL AND output IS NULL) OR "
            "(status IN ('queued','running') AND output IS NULL AND error IS NULL)",
            name="terminal_payload_consistent",
        ),
        sa.CheckConstraint(
            "completed_at IS NULL OR started_at IS NOT NULL",
            name="completed_requires_started",
        ),
        sa.CheckConstraint(
            "completed_at IS NULL OR completed_at >= started_at",
            name="completed_after_started",
        ),
    )
    op.create_index(
        "ix_execution_runs_tenant_created",
        "execution_runs",
        ["tenant_id", "created_at"],
    )
    op.create_index(
        "ix_execution_runs_tenant_agent_created",
        "execution_runs",
        ["tenant_id", "agent_id", "created_at"],
    )

    op.execute(
        "REVOKE ALL PRIVILEGES ON TABLE public.execution_runs FROM eaos_app, PUBLIC"
    )
    op.execute(
        "REVOKE SELECT (id,tenant_id,agent_id,agent_revision,actor_user_id,request_id,"
        "trace_id,status,input,output,error,created_at,started_at,completed_at) "
        "ON TABLE public.execution_runs FROM eaos_app"
    )
    op.execute(
        "REVOKE INSERT (tenant_id,agent_id,agent_revision,actor_user_id,request_id,"
        "trace_id,status,input,created_at,started_at,completed_at) "
        "ON TABLE public.execution_runs FROM eaos_app"
    )
    op.execute(
        "REVOKE UPDATE (status,output,error,started_at,completed_at) "
        "ON TABLE public.execution_runs FROM eaos_app"
    )

    op.execute("ALTER TABLE public.execution_runs ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE public.execution_runs FORCE ROW LEVEL SECURITY")
    op.execute(
        f"""
        CREATE POLICY {RUN_SELECT}
        ON public.execution_runs
        FOR SELECT
        TO eaos_app
        USING ({_RUN_PREDICATE})
        """
    )
    op.execute(
        f"""
        CREATE POLICY {RUN_INSERT}
        ON public.execution_runs
        FOR INSERT
        TO eaos_app
        WITH CHECK ({_RUN_INSERT_PREDICATE})
        """
    )
    op.execute(
        f"""
        CREATE POLICY {RUN_UPDATE}
        ON public.execution_runs
        FOR UPDATE
        TO eaos_app
        USING ({_RUN_UPDATE_PREDICATE})
        WITH CHECK ({_RUN_UPDATE_PREDICATE})
        """
    )
    op.execute(
        f"""
        CREATE POLICY {RUN_NO_DELETE}
        ON public.execution_runs
        AS RESTRICTIVE
        FOR DELETE
        TO eaos_app
        USING (false)
        """
    )

    op.execute(
        """
        CREATE FUNCTION prevent_execution_run_immutable_changes()
        RETURNS trigger
        LANGUAGE plpgsql
        AS $$
        BEGIN
            IF NEW.tenant_id IS DISTINCT FROM OLD.tenant_id
               OR NEW.agent_id IS DISTINCT FROM OLD.agent_id
               OR NEW.agent_revision IS DISTINCT FROM OLD.agent_revision
               OR NEW.actor_user_id IS DISTINCT FROM OLD.actor_user_id
               OR NEW.request_id IS DISTINCT FROM OLD.request_id
               OR NEW.trace_id IS DISTINCT FROM OLD.trace_id
               OR NEW.input IS DISTINCT FROM OLD.input
               OR NEW.created_at IS DISTINCT FROM OLD.created_at THEN
                RAISE EXCEPTION 'execution run identity/input fields are immutable';
            END IF;
            RETURN NEW;
        END;
        $$;
        """
    )
    op.execute(
        """
        CREATE TRIGGER execution_runs_immutable_fields
        BEFORE UPDATE ON public.execution_runs
        FOR EACH ROW EXECUTE FUNCTION prevent_execution_run_immutable_changes();
        """
    )

    op.execute(
        "GRANT SELECT (id,tenant_id,agent_id,agent_revision,actor_user_id,request_id,"
        "trace_id,status,input,output,error,created_at,started_at,completed_at) "
        "ON TABLE public.execution_runs TO eaos_app"
    )
    op.execute(
        "GRANT INSERT (tenant_id,agent_id,agent_revision,actor_user_id,request_id,"
        "trace_id,status,input,created_at,started_at,completed_at) "
        "ON TABLE public.execution_runs TO eaos_app"
    )
    op.execute(
        "GRANT UPDATE (status,output,error,started_at,completed_at) "
        "ON TABLE public.execution_runs TO eaos_app"
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS execution_runs_immutable_fields ON public.execution_runs")
    op.execute("DROP FUNCTION IF EXISTS prevent_execution_run_immutable_changes()")
    op.execute("DROP TABLE IF EXISTS public.execution_runs")
