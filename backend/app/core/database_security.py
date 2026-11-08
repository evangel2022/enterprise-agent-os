from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from app.core.config import AppSettings


class RuntimeRoleCheckError(RuntimeError):
    """The runtime database role failed a startup safety check."""


@dataclass(frozen=True, slots=True)
class RuntimeRoleReport:
    current_user: str
    session_user: str
    database_name: str
    database_owner: str
    role_is_superuser: bool
    role_bypasses_rls: bool
    role_membership_count: int
    can_set_role_eaos: bool
    owned_table_count: int


async def _one_row(connection: Any, sql: str) -> Any:
    result = await connection.execute(text(sql))
    return result.mappings().one_or_none()


async def _agent_security_failures(connection: Any) -> list[str]:
    """Check Stage 5.2 Agent RLS/grant invariants from the live catalog."""

    failures: list[str] = []

    table_rows = (
        (
            await connection.execute(
                text(
                    """
                    SELECT c.relname, c.relrowsecurity, c.relforcerowsecurity
                    FROM pg_class AS c
                    JOIN pg_namespace AS n ON n.oid = c.relnamespace
                    WHERE n.nspname = 'public'
                      AND c.relname IN ('agents', 'agent_events')
                    ORDER BY c.relname
                    """
                )
            )
        )
        .mappings()
        .all()
    )
    table_state = {str(row["relname"]): row for row in table_rows}
    for table in ("agents", "agent_events"):
        row = table_state.get(table)
        if row is None:
            failures.append(f"missing Agent table: {table}")
        elif not bool(row["relrowsecurity"]) or not bool(row["relforcerowsecurity"]):
            failures.append(f"{table} must have ENABLE and FORCE RLS")

    expected_policies = {
        ("agents", "agents_select", "PERMISSIVE", "SELECT"),
        ("agents", "agents_insert", "PERMISSIVE", "INSERT"),
        ("agents", "agents_update", "PERMISSIVE", "UPDATE"),
        ("agents", "agents_no_delete", "RESTRICTIVE", "DELETE"),
        ("agent_events", "agent_events_select", "PERMISSIVE", "SELECT"),
        ("agent_events", "agent_events_insert", "PERMISSIVE", "INSERT"),
        ("agent_events", "agent_events_no_update", "RESTRICTIVE", "UPDATE"),
        ("agent_events", "agent_events_no_delete", "RESTRICTIVE", "DELETE"),
    }
    policy_rows = (
        (
            await connection.execute(
                text(
                    """
                    SELECT tablename, policyname, permissive, cmd,
                           COALESCE(qual, '') AS qual,
                           COALESCE(with_check, '') AS with_check,
                           array_to_string(roles, ',') AS roles
                    FROM pg_policies
                    WHERE schemaname = 'public'
                      AND tablename IN ('agents', 'agent_events')
                    """
                )
            )
        )
        .mappings()
        .all()
    )
    policies = {
        (
            str(row["tablename"]),
            str(row["policyname"]),
            str(row["permissive"]),
            str(row["cmd"]),
        ): row
        for row in policy_rows
    }
    if set(policies) != expected_policies:
        failures.append("Agent RLS policy set is missing or contains unexpected policies")
    for key, row in policies.items():
        if "eaos_app" not in str(row["roles"]).split(","):
            failures.append(f"policy {key[1]} is not bound to eaos_app")

    def has_expression(table: str, name: str, field: str, needle: str) -> bool:
        row = policies.get((table, name, "PERMISSIVE", field))
        if row is None:
            return False
        expression = f"{row['qual']} {row['with_check']}"
        return needle in expression

    required_expressions = {
        ("agents", "agents_select", "SELECT", "eaos.tenant_id"),
        ("agents", "agents_select", "SELECT", "eaos.user_id"),
        ("agents", "agents_select", "SELECT", "tenant_memberships"),
        ("agents", "agents_select", "SELECT", "tenants"),
        ("agents", "agents_select", "SELECT", "active"),
        ("agents", "agents_insert", "INSERT", "eaos.tenant_id"),
        ("agents", "agents_insert", "INSERT", "eaos.user_id"),
        ("agents", "agents_insert", "INSERT", "tenant_memberships"),
        ("agents", "agents_insert", "INSERT", "tenants"),
        ("agents", "agents_insert", "INSERT", "active"),
        ("agents", "agents_insert", "INSERT", "created_by"),
        ("agents", "agents_insert", "INSERT", "updated_by"),
        ("agents", "agents_update", "UPDATE", "eaos.tenant_id"),
        ("agents", "agents_update", "UPDATE", "eaos.user_id"),
        ("agents", "agents_update", "UPDATE", "tenant_memberships"),
        ("agents", "agents_update", "UPDATE", "tenants"),
        ("agents", "agents_update", "UPDATE", "active"),
        ("agents", "agents_update", "UPDATE", "updated_by"),
        ("agent_events", "agent_events_select", "SELECT", "eaos.tenant_id"),
        ("agent_events", "agent_events_select", "SELECT", "eaos.user_id"),
        ("agent_events", "agent_events_select", "SELECT", "tenant_memberships"),
        ("agent_events", "agent_events_select", "SELECT", "tenants"),
        ("agent_events", "agent_events_select", "SELECT", "agents"),
        ("agent_events", "agent_events_insert", "INSERT", "eaos.tenant_id"),
        ("agent_events", "agent_events_insert", "INSERT", "eaos.user_id"),
        ("agent_events", "agent_events_insert", "INSERT", "tenant_memberships"),
        ("agent_events", "agent_events_insert", "INSERT", "tenants"),
        ("agent_events", "agent_events_insert", "INSERT", "agents"),
        ("agent_events", "agent_events_insert", "INSERT", "actor_user_id"),
    }
    for table, name, field, needle in required_expressions:
        if not has_expression(table, name, field, needle):
            failures.append(f"policy {name} lacks required predicate fragment: {needle}")

    table_level_grants = (
        await connection.execute(
            text(
                """
                SELECT count(*) AS grant_count
                FROM information_schema.role_table_grants
                WHERE table_schema = 'public'
                  AND table_name IN ('agents', 'agent_events')
                  AND grantee = current_user
                """
            )
        )
    ).scalar_one()
    if int(table_level_grants):
        failures.append("runtime role has forbidden table-level Agent privileges")

    approved_agent_select = {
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
    }
    approved_agent_insert = {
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
    }
    approved_agent_update = {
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
    }
    approved_event_select = {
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
    }
    approved_event_insert = {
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
    }
    for table, columns, privilege in (
        ("agents", approved_agent_select, "SELECT"),
        ("agents", approved_agent_insert, "INSERT"),
        ("agents", approved_agent_update, "UPDATE"),
        ("agent_events", approved_event_select, "SELECT"),
        ("agent_events", approved_event_insert, "INSERT"),
    ):
        for column in columns:
            granted = (
                await connection.execute(
                    text("SELECT has_column_privilege(current_user, :table, :column, :privilege)"),
                    {
                        "table": f"public.{table}",
                        "column": column,
                        "privilege": privilege,
                    },
                )
            ).scalar_one()
            if not bool(granted):
                failures.append(f"missing Agent column privilege: {table}.{column} {privilege}")

    for column in {"id", "tenant_id", "slug", "created_by", "created_at"}:
        granted = (
            await connection.execute(
                text(
                    "SELECT has_column_privilege(current_user, 'public.agents', :column, 'UPDATE')"
                ),
                {"column": column},
            )
        ).scalar_one()
        if bool(granted):
            failures.append(f"forbidden Agent UPDATE column privilege: agents.{column}")

    for column in approved_event_select:
        granted = (
            await connection.execute(
                text(
                    "SELECT has_column_privilege("
                    "current_user, 'public.agent_events', :column, 'UPDATE')"
                ),
                {"column": column},
            )
        ).scalar_one()
        if bool(granted):
            failures.append(f"forbidden event UPDATE column privilege: agent_events.{column}")

    public_grants = (
        (
            await connection.execute(
                text(
                    """
                    SELECT count(*) AS table_grants
                    FROM information_schema.role_table_grants
                    WHERE table_schema = 'public'
                      AND grantee = 'PUBLIC'
                      AND table_name IN ('agents', 'agent_events')
                    """
                )
            )
        )
        .mappings()
        .one()
    )
    if int(public_grants["table_grants"]):
        failures.append("PUBLIC has Agent table grants")

    public_column_grants = (
        (
            await connection.execute(
                text(
                    """
                    SELECT count(*) AS column_grants
                    FROM information_schema.role_column_grants
                    WHERE table_schema = 'public'
                      AND grantee = 'PUBLIC'
                      AND table_name IN ('agents', 'agent_events')
                    """
                )
            )
        )
        .mappings()
        .one()
    )
    if int(public_column_grants["column_grants"]):
        failures.append("PUBLIC has Agent column grants")

    composite_fk = (
        (
            await connection.execute(
                text(
                    """
                    SELECT count(*) AS fk_count
                    FROM pg_constraint
                    WHERE conname = 'fk_agent_events_agent_tenant'
                      AND conrelid = 'public.agent_events'::regclass
                      AND contype = 'f'
                    """
                )
            )
        )
        .mappings()
        .one()
    )
    if int(composite_fk["fk_count"]) != 1:
        failures.append("agent_events composite tenant/Agent FK is missing")

    return failures


async def verify_runtime_database_role(
    engine: AsyncEngine,
    settings: AppSettings,
) -> RuntimeRoleReport:
    """Fail closed unless the live connection uses the least-privilege app role.

    This is a read-only catalog check. It never creates roles, changes grants,
    sets GUCs, or writes application data. The engine must be the runtime app
    engine, not a migration/bootstrap engine.
    """

    try:
        async with engine.connect() as connection:
            agent_failures: list[str] = []
            role = await _one_row(
                connection,
                """
                SELECT
                  current_user AS current_user,
                  session_user AS session_user,
                  current_database() AS database_name,
                  r.rolsuper AS role_is_superuser,
                  r.rolbypassrls AS role_bypasses_rls,
                  pg_get_userbyid(db.datdba) AS database_owner
                FROM pg_roles AS r
                CROSS JOIN pg_database AS db
                WHERE r.rolname = current_user
                  AND db.datname = current_database()
                """,
            )
            if role is None:
                raise RuntimeRoleCheckError(
                    "Runtime database role verification returned no result."
                )

            memberships = await _one_row(
                connection,
                """
                SELECT count(*) AS role_membership_count
                FROM pg_auth_members AS am
                JOIN pg_roles AS member ON member.oid = am.member
                WHERE member.rolname = current_user
                """,
            )
            if memberships is None:
                raise RuntimeRoleCheckError(
                    "Runtime database role membership verification was incomplete."
                )

            set_role = await _one_row(
                connection,
                """
                SELECT pg_has_role(current_user, 'eaos', 'MEMBER') AS can_set_role_eaos
                """,
            )
            if set_role is None:
                raise RuntimeRoleCheckError(
                    "Runtime database SET ROLE verification was incomplete."
                )

            owned_tables = await _one_row(
                connection,
                """
                SELECT count(*) AS owned_table_count
                FROM pg_class AS c
                JOIN pg_namespace AS n ON n.oid = c.relnamespace
                WHERE n.nspname = 'public'
                  AND c.relkind IN ('r', 'p')
                  AND pg_get_userbyid(c.relowner) = current_user
                """,
            )
            if owned_tables is None:
                raise RuntimeRoleCheckError(
                    "Runtime database table-owner verification was incomplete."
                )

            privileges = await _one_row(
                connection,
                """
                SELECT
                  has_table_privilege(current_user, 'public.users', 'SELECT')
                    AS users_table_select,
                  has_table_privilege(current_user, 'public.tenants', 'SELECT')
                    AS tenants_table_select,
                  has_table_privilege(current_user, 'public.tenant_memberships', 'SELECT')
                    AS memberships_table_select,
                  has_column_privilege(current_user, 'public.users', 'id', 'SELECT')
                    AS users_id,
                  has_column_privilege(current_user, 'public.users', 'oidc_issuer', 'SELECT')
                    AS users_issuer,
                  has_column_privilege(current_user, 'public.users', 'oidc_subject', 'SELECT')
                    AS users_subject,
                  has_column_privilege(current_user, 'public.users', 'is_active', 'SELECT')
                    AS users_active,
                  has_column_privilege(current_user, 'public.users', 'email', 'SELECT')
                    AS users_email,
                  has_column_privilege(current_user, 'public.users', 'display_name', 'SELECT')
                    AS users_display,
                  has_column_privilege(current_user, 'public.tenant_memberships', 'id', 'SELECT')
                    AS memberships_id,
                  has_column_privilege(
                    current_user, 'public.tenant_memberships', 'tenant_id', 'SELECT'
                  ) AS memberships_tenant,
                  has_column_privilege(
                    current_user, 'public.tenant_memberships', 'user_id', 'SELECT'
                  ) AS memberships_user,
                  has_column_privilege(current_user, 'public.tenant_memberships', 'role', 'SELECT')
                    AS memberships_role,
                  has_column_privilege(
                    current_user, 'public.tenant_memberships', 'status', 'SELECT'
                  ) AS memberships_status,
                  has_column_privilege(current_user, 'public.tenants', 'id', 'SELECT')
                    AS tenants_id,
                  has_column_privilege(current_user, 'public.tenants', 'slug', 'SELECT')
                    AS tenants_slug,
                  has_column_privilege(current_user, 'public.tenants', 'name', 'SELECT')
                    AS tenants_name,
                  has_column_privilege(current_user, 'public.tenants', 'status', 'SELECT')
                    AS tenants_status,
                  has_table_privilege(current_user, 'public.users', 'INSERT')
                    OR has_table_privilege(current_user, 'public.users', 'UPDATE')
                    OR has_table_privilege(current_user, 'public.users', 'DELETE')
                    AS users_write,
                  has_table_privilege(current_user, 'public.tenants', 'INSERT')
                    OR has_table_privilege(current_user, 'public.tenants', 'UPDATE')
                    OR has_table_privilege(current_user, 'public.tenants', 'DELETE')
                    AS tenants_write,
                  has_table_privilege(current_user, 'public.tenant_memberships', 'INSERT')
                    OR has_table_privilege(current_user, 'public.tenant_memberships', 'UPDATE')
                    OR has_table_privilege(current_user, 'public.tenant_memberships', 'DELETE')
                    AS memberships_write,
                  has_schema_privilege(current_user, 'public', 'CREATE') AS schema_create
                """,
            )
            if privileges is None:
                raise RuntimeRoleCheckError(
                    "Runtime database privilege verification was incomplete."
                )

            agent_failures = await _agent_security_failures(connection)
    except RuntimeRoleCheckError:
        raise
    except Exception as exc:
        raise RuntimeRoleCheckError(
            "Runtime database role verification failed; refusing to start."
        ) from exc

    current_user = str(role["current_user"])
    session_user = str(role["session_user"])
    database_name = str(role["database_name"])
    database_owner = str(role["database_owner"])
    role_is_superuser = bool(role["role_is_superuser"])
    role_bypasses_rls = bool(role["role_bypasses_rls"])
    role_membership_count = int(memberships["role_membership_count"])
    can_set_role_eaos = bool(set_role["can_set_role_eaos"])
    owned_table_count = int(owned_tables["owned_table_count"])

    failures: list[str] = []
    if not settings.app_db_user or current_user != settings.app_db_user:
        failures.append("current_user does not match the configured runtime role")
    if session_user != settings.app_db_user:
        failures.append("session_user does not match the configured runtime role")
    if role_is_superuser:
        failures.append("runtime role is SUPERUSER")
    if role_bypasses_rls:
        failures.append("runtime role has BYPASSRLS")
    if role_membership_count:
        failures.append("runtime role has role memberships")
    if can_set_role_eaos:
        failures.append("runtime role can SET ROLE eaos")
    if owned_table_count:
        failures.append("runtime role owns application tables")
    if database_owner == current_user:
        failures.append("runtime role owns the application database")
    if database_name != settings.postgres_db:
        failures.append("connected database does not match configuration")
    if bool(privileges["users_table_select"]) or bool(privileges["tenants_table_select"]):
        failures.append("runtime role has table-level SELECT on protected tables")
    if bool(privileges["memberships_table_select"]):
        failures.append("runtime role has membership table-level SELECT")
    approved_columns = (
        "users_id",
        "users_issuer",
        "users_subject",
        "users_active",
        "memberships_id",
        "memberships_tenant",
        "memberships_user",
        "memberships_role",
        "memberships_status",
        "tenants_id",
        "tenants_slug",
        "tenants_name",
        "tenants_status",
    )
    for column in approved_columns:
        if not bool(privileges[column]):
            failures.append(f"missing approved column privilege: {column}")
    forbidden_columns = ("users_email", "users_display")
    for column in forbidden_columns:
        if bool(privileges[column]):
            failures.append(f"unexpected column privilege: {column}")
    if (
        bool(privileges["users_write"])
        or bool(privileges["tenants_write"])
        or bool(privileges["memberships_write"])
    ):
        failures.append("runtime role has write privileges on protected tables")
    if bool(privileges["schema_create"]):
        failures.append("runtime role can create schema objects")
    failures.extend(agent_failures)

    if failures:
        raise RuntimeRoleCheckError("Runtime database role is not safe: " + "; ".join(failures))

    return RuntimeRoleReport(
        current_user=current_user,
        session_user=session_user,
        database_name=database_name,
        database_owner=database_owner,
        role_is_superuser=role_is_superuser,
        role_bypasses_rls=role_bypasses_rls,
        role_membership_count=role_membership_count,
        can_set_role_eaos=can_set_role_eaos,
        owned_table_count=owned_table_count,
    )
