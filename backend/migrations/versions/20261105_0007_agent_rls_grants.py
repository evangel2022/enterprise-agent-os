"""Apply Stage 5.2 Agent RLS and least-privilege runtime grants.

Revision ID: 0007_agent_rls_grants
Revises: 0006_agent_registry
Create Date: 2026-11-05

The runtime role receives only approved column privileges. DELETE on agents and
UPDATE/DELETE on events remain unavailable, and restrictive policies fail closed
if a future permission is accidentally added.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0007_agent_rls_grants"
down_revision: str | None = "0006_agent_registry"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

AGENTS_SELECT = "agents_select"
AGENTS_INSERT = "agents_insert"
AGENTS_UPDATE = "agents_update"
AGENTS_NO_DELETE = "agents_no_delete"
EVENTS_SELECT = "agent_events_select"
EVENTS_INSERT = "agent_events_insert"
EVENTS_NO_UPDATE = "agent_events_no_update"
EVENTS_NO_DELETE = "agent_events_no_delete"

AGENT_SELECT_COLUMNS = (
    "id",
    "tenant_id",
    "slug",
    "name",
    "description",
    "agent_type",
    "status",
    "risk_level",
    "configuration",
    "revision",
    "created_by",
    "updated_by",
    "created_at",
    "updated_at",
    "archived_at",
    "archived_by",
)
AGENT_INSERT_COLUMNS = (
    "tenant_id",
    "slug",
    "name",
    "description",
    "agent_type",
    "status",
    "risk_level",
    "configuration",
    "revision",
    "created_by",
    "updated_by",
)
AGENT_UPDATE_COLUMNS = (
    "name",
    "description",
    "agent_type",
    "status",
    "risk_level",
    "configuration",
    "revision",
    "updated_by",
    "updated_at",
    "archived_at",
    "archived_by",
)
EVENT_SELECT_COLUMNS = (
    "id",
    "tenant_id",
    "agent_id",
    "actor_user_id",
    "action",
    "from_status",
    "to_status",
    "reason",
    "revision",
    "request_id",
    "occurred_at",
    "metadata",
)
EVENT_INSERT_COLUMNS = (
    "tenant_id",
    "agent_id",
    "actor_user_id",
    "action",
    "from_status",
    "to_status",
    "reason",
    "revision",
    "request_id",
    "metadata",
)

_AGENT_PREDICATE = """
    tenant_id = NULLIF(current_setting('eaos.tenant_id', true), '')::uuid
    AND EXISTS (
        SELECT 1
        FROM tenant_memberships AS tm
        WHERE tm.tenant_id = agents.tenant_id
          AND tm.user_id = NULLIF(current_setting('eaos.user_id', true), '')::uuid
          AND tm.status = 'active'
    )
    AND EXISTS (
        SELECT 1
        FROM tenants AS t
        WHERE t.id = agents.tenant_id
          AND t.status = 'active'
    )
"""

_AGENT_INSERT_PREDICATE = (
    _AGENT_PREDICATE
    + """
    AND created_by = NULLIF(current_setting('eaos.user_id', true), '')::uuid
    AND updated_by = NULLIF(current_setting('eaos.user_id', true), '')::uuid
"""
)

_AGENT_UPDATE_PREDICATE = (
    _AGENT_PREDICATE
    + """
    AND updated_by = NULLIF(current_setting('eaos.user_id', true), '')::uuid
"""
)

_EVENT_PREDICATE = """
    tenant_id = NULLIF(current_setting('eaos.tenant_id', true), '')::uuid
    AND EXISTS (
        SELECT 1
        FROM tenant_memberships AS tm
        WHERE tm.tenant_id = agent_events.tenant_id
          AND tm.user_id = NULLIF(current_setting('eaos.user_id', true), '')::uuid
          AND tm.status = 'active'
    )
    AND EXISTS (
        SELECT 1
        FROM tenants AS t
        WHERE t.id = agent_events.tenant_id
          AND t.status = 'active'
    )
    AND EXISTS (
        SELECT 1
        FROM agents AS a
        WHERE a.id = agent_events.agent_id
          AND a.tenant_id = agent_events.tenant_id
    )
"""

_EVENT_INSERT_PREDICATE = (
    _EVENT_PREDICATE
    + """
    AND actor_user_id = NULLIF(current_setting('eaos.user_id', true), '')::uuid
"""
)


def _revoke_agent_access() -> None:
    op.execute(
        "REVOKE ALL PRIVILEGES ON TABLE public.agents, public.agent_events FROM eaos_app, PUBLIC"
    )
    op.execute(
        "REVOKE SELECT (id,tenant_id,slug,name,description,agent_type,status,"
        "risk_level,configuration,revision,created_by,updated_by,created_at,"
        "updated_at,archived_at,archived_by) ON TABLE public.agents FROM eaos_app"
    )
    op.execute(
        "REVOKE INSERT (tenant_id,slug,name,description,agent_type,status,risk_level,"
        "configuration,revision,created_by,updated_by) ON TABLE public.agents FROM eaos_app"
    )
    op.execute(
        "REVOKE UPDATE (name,description,agent_type,status,risk_level,configuration,"
        "revision,updated_by,updated_at,archived_at,archived_by) "
        "ON TABLE public.agents FROM eaos_app"
    )
    op.execute(
        "REVOKE SELECT (id,tenant_id,agent_id,actor_user_id,action,from_status,"
        "to_status,reason,revision,request_id,occurred_at,metadata) "
        "ON TABLE public.agent_events FROM eaos_app"
    )
    op.execute(
        "REVOKE INSERT (tenant_id,agent_id,actor_user_id,action,from_status,to_status,"
        "reason,revision,request_id,metadata) ON TABLE public.agent_events FROM eaos_app"
    )


def upgrade() -> None:
    _revoke_agent_access()

    op.execute("ALTER TABLE public.agents ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE public.agents FORCE ROW LEVEL SECURITY")
    op.execute(
        f"""
        CREATE POLICY {AGENTS_SELECT}
        ON public.agents
        FOR SELECT
        TO eaos_app
        USING ({_AGENT_PREDICATE})
        """
    )
    op.execute(
        f"""
        CREATE POLICY {AGENTS_INSERT}
        ON public.agents
        FOR INSERT
        TO eaos_app
        WITH CHECK ({_AGENT_INSERT_PREDICATE})
        """
    )
    op.execute(
        f"""
        CREATE POLICY {AGENTS_UPDATE}
        ON public.agents
        FOR UPDATE
        TO eaos_app
        USING ({_AGENT_PREDICATE})
        WITH CHECK ({_AGENT_UPDATE_PREDICATE})
        """
    )
    op.execute(
        f"""
        CREATE POLICY {AGENTS_NO_DELETE}
        ON public.agents
        AS RESTRICTIVE
        FOR DELETE
        TO eaos_app
        USING (false)
        """
    )

    op.execute("ALTER TABLE public.agent_events ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE public.agent_events FORCE ROW LEVEL SECURITY")
    op.execute(
        f"""
        CREATE POLICY {EVENTS_SELECT}
        ON public.agent_events
        FOR SELECT
        TO eaos_app
        USING ({_EVENT_PREDICATE})
        """
    )
    op.execute(
        f"""
        CREATE POLICY {EVENTS_INSERT}
        ON public.agent_events
        FOR INSERT
        TO eaos_app
        WITH CHECK ({_EVENT_INSERT_PREDICATE})
        """
    )
    op.execute(
        f"""
        CREATE POLICY {EVENTS_NO_UPDATE}
        ON public.agent_events
        AS RESTRICTIVE
        FOR UPDATE
        TO eaos_app
        USING (false)
        WITH CHECK (false)
        """
    )
    op.execute(
        f"""
        CREATE POLICY {EVENTS_NO_DELETE}
        ON public.agent_events
        AS RESTRICTIVE
        FOR DELETE
        TO eaos_app
        USING (false)
        """
    )

    op.execute(
        "GRANT SELECT (id,tenant_id,slug,name,description,agent_type,status,"
        "risk_level,configuration,revision,created_by,updated_by,created_at,"
        "updated_at,archived_at,archived_by) ON TABLE public.agents TO eaos_app"
    )
    op.execute(
        "GRANT INSERT (tenant_id,slug,name,description,agent_type,status,risk_level,"
        "configuration,revision,created_by,updated_by) ON TABLE public.agents TO eaos_app"
    )
    op.execute(
        "GRANT UPDATE (name,description,agent_type,status,risk_level,configuration,"
        "revision,updated_by,updated_at,archived_at,archived_by) "
        "ON TABLE public.agents TO eaos_app"
    )
    op.execute(
        "GRANT SELECT (id,tenant_id,agent_id,actor_user_id,action,from_status,"
        "to_status,reason,revision,request_id,occurred_at,metadata) "
        "ON TABLE public.agent_events TO eaos_app"
    )
    op.execute(
        "GRANT INSERT (tenant_id,agent_id,actor_user_id,action,from_status,to_status,"
        "reason,revision,request_id,metadata) ON TABLE public.agent_events TO eaos_app"
    )


def downgrade() -> None:
    bind = op.get_bind()
    agent_count = bind.scalar(sa.text("SELECT count(*) FROM agents"))
    event_count = bind.scalar(sa.text("SELECT count(*) FROM agent_events"))
    if agent_count or event_count:
        raise RuntimeError(
            "Refusing Stage 5.2 downgrade: Agent or event data exists. "
            "Preserve a controlled backup and migrate the data before downgrading."
        )

    for policy, table in (
        (AGENTS_SELECT, "agents"),
        (AGENTS_INSERT, "agents"),
        (AGENTS_UPDATE, "agents"),
        (AGENTS_NO_DELETE, "agents"),
        (EVENTS_SELECT, "agent_events"),
        (EVENTS_INSERT, "agent_events"),
        (EVENTS_NO_UPDATE, "agent_events"),
        (EVENTS_NO_DELETE, "agent_events"),
    ):
        op.execute(f"DROP POLICY IF EXISTS {policy} ON public.{table}")

    _revoke_agent_access()
    op.execute("ALTER TABLE public.agents NO FORCE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE public.agents DISABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE public.agent_events NO FORCE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE public.agent_events DISABLE ROW LEVEL SECURITY")
