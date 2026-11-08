from __future__ import annotations

import asyncio
import os
import subprocess
import sys
from collections.abc import AsyncIterator
from pathlib import Path
from uuid import UUID

import asyncpg
import pytest
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.api.etag import build_etag, parse_if_match
from app.core.errors import AppError
from app.core.security import AuthenticatedPrincipal
from app.core.tenancy import TenantContext
from app.core.uow import RequestUnitOfWork
from app.domain.exceptions import (
    AgentPermissionDeniedError,
    AgentRevisionConflictError,
)
from app.domain.models import AgentAction, AgentStatus, MembershipRole
from app.services.agent_service import AgentService
from app.services.membership_resolver import MembershipResolver

TENANT_A = UUID("f2100000-0000-0000-0000-000000000001")
TENANT_B = UUID("f2100000-0000-0000-0000-000000000002")
USER_A = UUID("f2200000-0000-0000-0000-000000000001")
USER_B = UUID("f2200000-0000-0000-0000-000000000002")
MEMBERSHIP_A = UUID("f2300000-0000-0000-0000-000000000001")
MEMBERSHIP_B = UUID("f2300000-0000-0000-0000-000000000002")
AGENT_A = UUID("f2400000-0000-0000-0000-000000000001")
AGENT_B = UUID("f2400000-0000-0000-0000-000000000002")
REQUEST_ID = "f2-integration-request-0001"
RUN_UUID = UUID(os.environ.get("EAOS_TEST_RUN_ID", "00000000-0000-0000-0000-000000000000"))

pytestmark = pytest.mark.skipif(
    not os.environ.get("EAOS_TEST_RUN_ID"),
    reason="PostgreSQL F2 harness is not configured",
)


def _secret(path_env: str) -> str:
    value = Path(os.environ[path_env]).read_text(encoding="utf-8").rstrip("\r\n")
    if not value:
        raise RuntimeError("empty synthetic secret file")
    return value


async def _quote_literal(conn: asyncpg.Connection, value: str) -> str:
    return str(await conn.fetchval("SELECT quote_literal($1)", value))


def _ident(value: str) -> str:
    return '"' + value.replace('"', '""') + '"'


async def _bootstrap() -> None:
    target = os.environ["EAOS_TEST_DATABASE_NAME"]
    migration_user = os.environ["EAOS_TEST_MIGRATION_USER"]
    runtime_user = os.environ["EAOS_TEST_RUNTIME_USER"]
    bootstrap_password = _secret("EAOS_F2_BOOTSTRAP_PASSWORD_FILE")
    migration_password = _secret("EAOS_TEST_MIGRATION_PASSWORD_FILE")
    runtime_password = _secret("EAOS_TEST_RUNTIME_PASSWORD_FILE")

    conn = await asyncpg.connect(
        host="postgres",
        port=5432,
        user="postgres",
        password=bootstrap_password,
        database="postgres",
    )
    try:
        for role, password, login in (
            ("eaos", None, False),
            (migration_user, migration_password, True),
            (runtime_user, runtime_password, True),
        ):
            role_sql = (
                f"CREATE ROLE {_ident(role)} "
                f"{'LOGIN' if login else 'NOLOGIN'} NOSUPERUSER NOBYPASSRLS NOINHERIT"
            )
            if password:
                role_sql += " PASSWORD " + await _quote_literal(conn, password)
            await conn.execute(role_sql)
        await conn.execute(f"CREATE DATABASE {_ident(target)} OWNER {_ident(migration_user)}")
        await conn.execute(f"REVOKE ALL ON DATABASE {_ident(target)} FROM PUBLIC")
        await conn.execute(
            f"GRANT CONNECT ON DATABASE {_ident(target)} "
            f"TO {_ident(migration_user)}, {_ident(runtime_user)}"
        )
        db = await asyncpg.connect(
            host="postgres",
            port=5432,
            user="postgres",
            password=bootstrap_password,
            database=target,
        )
        try:
            await db.execute("REVOKE CREATE ON SCHEMA public FROM PUBLIC")
            await db.execute("GRANT USAGE ON SCHEMA public TO " + _ident(runtime_user))
            await db.execute(
                "CREATE TABLE public.eaos_test_run_marker ("
                "run_id uuid PRIMARY KEY, created_at timestamptz NOT NULL DEFAULT now())"
            )
            await db.execute("REVOKE ALL ON TABLE public.eaos_test_run_marker FROM PUBLIC")
            await db.execute(
                f"GRANT SELECT ON TABLE public.eaos_test_run_marker "
                f"TO {_ident(migration_user)}, {_ident(runtime_user)}"
            )
            await db.execute(
                "INSERT INTO public.eaos_test_run_marker (run_id) VALUES ($1)",
                RUN_UUID,
            )
        finally:
            await db.close()

        migration_conn = await asyncpg.connect(
            host="postgres",
            port=5432,
            user=migration_user,
            password=migration_password,
            database=target,
        )
        try:
            assert await migration_conn.fetchval("SELECT current_user") == migration_user
            assert await migration_conn.fetchval("SELECT current_database()") == target
            assert await migration_conn.fetchval(
                "SELECT EXISTS (SELECT 1 FROM public.eaos_test_run_marker WHERE run_id=$1)",
                RUN_UUID,
            )
        finally:
            await migration_conn.close()
    finally:
        await conn.close()


def _run_alembic(env: dict[str, str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "alembic", "-c", "alembic.ini", "upgrade", "head"],
        cwd="/app/backend",
        env=env,
        capture_output=True,
        text=True,
        timeout=180,
        check=False,
    )


async def _migrate() -> None:
    env = os.environ.copy()
    env["PYTHONPATH"] = "/app/backend"
    proc = await asyncio.to_thread(_run_alembic, env)
    if proc.stdout:
        print("ALEMBIC_STDOUT=" + proc.stdout[-4000:])
    if proc.stderr:
        print("ALEMBIC_STDERR=" + proc.stderr[-4000:])
    if proc.returncode != 0:
        output = (proc.stdout + "\n" + proc.stderr)[-4000:]
        raise RuntimeError("Alembic migration failed:\n" + output)

    migration_password = _secret("EAOS_TEST_MIGRATION_PASSWORD_FILE")
    conn = await asyncpg.connect(
        host="postgres",
        port=5432,
        user=os.environ["EAOS_TEST_MIGRATION_USER"],
        password=migration_password,
        database=os.environ["EAOS_TEST_DATABASE_NAME"],
    )
    try:
        tenants = await conn.fetchval("SELECT to_regclass('public.tenants')::text")
        version = await conn.fetchval("SELECT version_num FROM alembic_version")
        print(f"ALEMBIC_TENANTS={tenants} ALEMBIC_VERSION={version}")
        if not tenants:
            raise RuntimeError("Alembic completed without creating public.tenants")
    finally:
        await conn.close()


async def _seed() -> None:
    bootstrap_password = _secret("EAOS_F2_BOOTSTRAP_PASSWORD_FILE")
    target = os.environ["EAOS_TEST_DATABASE_NAME"]
    conn = await asyncpg.connect(
        host="postgres",
        port=5432,
        user="postgres",
        password=bootstrap_password,
        database=target,
    )
    try:
        await conn.execute(
            """
            INSERT INTO tenants (id, slug, name, status)
            VALUES ($1, 'f2-a', 'F2 A', 'active'), ($2, 'f2-b', 'F2 B', 'active')
            """,
            TENANT_A,
            TENANT_B,
        )
        await conn.execute(
            """
            INSERT INTO users
              (id, email, display_name, is_active, oidc_issuer, oidc_subject)
            VALUES
              ($1, 'f2-a@example.invalid', 'F2 A', true,
               'https://f2.invalid', 'f2-a'),
              ($2, 'f2-b@example.invalid', 'F2 B', true,
               'https://f2.invalid', 'f2-b')
            """,
            USER_A,
            USER_B,
        )
        await conn.execute(
            """
            INSERT INTO tenant_memberships
              (id, tenant_id, user_id, role, status)
            VALUES
              ($1, $3, $5, 'owner', 'active'),
              ($2, $4, $6, 'owner', 'active')
            """,
            MEMBERSHIP_A,
            MEMBERSHIP_B,
            TENANT_A,
            TENANT_B,
            USER_A,
            USER_B,
        )
        await conn.execute(
            """
            INSERT INTO agents
              (id, tenant_id, slug, name, description, agent_type, status,
               risk_level, configuration, revision, created_by, updated_by)
            VALUES
              ($1, $3, 'f2-a-agent', 'F2 A Agent', 'A', 'assistant', 'draft',
               'low', '{"schema_version": 1, "tags": ["f2"], "declared_tools": []}'::jsonb,
               1, $5, $5),
              ($2, $4, 'f2-b-agent', 'F2 B Agent', 'B', 'assistant', 'draft',
               'low', '{"schema_version": 1, "tags": ["f2"], "declared_tools": []}'::jsonb,
               1, $6, $6)
            """,
            AGENT_A,
            AGENT_B,
            TENANT_A,
            TENANT_B,
            USER_A,
            USER_B,
        )
    finally:
        await conn.close()


@pytest.fixture(scope="module", autouse=True)
def f2_environment() -> None:
    if not os.environ.get("EAOS_TEST_RUN_ID"):
        pytest.skip("PostgreSQL F2 harness is not configured")
    asyncio.run(_bootstrap())
    asyncio.run(_migrate())
    asyncio.run(_seed())


def _context(role: MembershipRole, user: UUID, tenant: UUID) -> TenantContext:
    return TenantContext(
        user_id=user,
        tenant_id=tenant,
        membership_id=MEMBERSHIP_A if tenant == TENANT_A else MEMBERSHIP_B,
        role=role,
    )


async def _session_with_context(
    factory: async_sessionmaker[AsyncSession],
    *,
    user: UUID,
    tenant: UUID,
) -> AsyncIterator[AsyncSession]:
    session = factory()
    await session.begin()
    await session.execute(
        text("SELECT set_config('eaos.user_id', :value, true)"),
        {"value": str(user)},
    )
    await session.execute(
        text("SELECT set_config('eaos.tenant_id', :value, true)"),
        {"value": str(tenant)},
    )
    try:
        yield session
    finally:
        await session.rollback()
        await session.close()


async def test_migration_chain_and_runtime_role(pg_runtime_engine, pg_migration_engine) -> None:
    async with pg_migration_engine.connect() as migration_conn:
        migration_identity = (
            (
                await migration_conn.execute(
                    text(
                        """
                    SELECT current_user, session_user, current_database(),
                           (SELECT count(*) FROM pg_auth_members am
                            JOIN pg_roles m ON m.oid=am.member
                            WHERE m.rolname=current_user) AS memberships,
                           (SELECT pg_get_userbyid(datdba) FROM pg_database
                            WHERE datname=current_database()) AS database_owner
                    FROM pg_roles r WHERE r.rolname=current_user
                    """
                    )
                )
            )
            .mappings()
            .one()
        )
        assert migration_identity["current_user"] == os.environ["EAOS_TEST_MIGRATION_USER"]
        assert migration_identity["session_user"] == os.environ["EAOS_TEST_MIGRATION_USER"]
        assert migration_identity["current_database"] == os.environ["EAOS_TEST_DATABASE_NAME"]
        assert migration_identity["memberships"] == 0
        assert migration_identity["database_owner"] == os.environ["EAOS_TEST_MIGRATION_USER"]
        version = (
            await migration_conn.execute(text("SELECT version_num FROM alembic_version"))
        ).scalar_one()
        assert version == "0007_agent_rls_grants"
        assert (
            await migration_conn.execute(text("SELECT current_database()"))
        ).scalar_one() == os.environ["EAOS_TEST_DATABASE_NAME"]

    async with pg_runtime_engine.connect() as conn:
        role = (
            (
                await conn.execute(
                    text(
                        """
                    SELECT current_user, session_user, r.rolsuper, r.rolbypassrls,
                           (SELECT count(*) FROM pg_auth_members am
                            JOIN pg_roles m ON m.oid=am.member
                            WHERE m.rolname=current_user) AS memberships,
                           (SELECT count(*) FROM pg_class c
                            JOIN pg_namespace n ON n.oid=c.relnamespace
                            WHERE n.nspname='public' AND c.relkind IN ('r','p')
                              AND pg_get_userbyid(c.relowner)=current_user) AS owned
                    FROM pg_roles r WHERE r.rolname=current_user
                    """
                    )
                )
            )
            .mappings()
            .one()
        )
        assert role["current_user"] == "eaos_app"
        assert role["session_user"] == "eaos_app"
        assert role["rolsuper"] is False
        assert role["rolbypassrls"] is False
        assert role["memberships"] == 0
        assert role["owned"] == 0
        with pytest.raises(SQLAlchemyError) as version_exc:
            await conn.execute(text("SELECT version_num FROM alembic_version"))
        assert getattr(version_exc.value.orig, "sqlstate", None) == "42501"


async def test_marker_permissions_and_runtime_privileges(pg_runtime_engine) -> None:
    async with pg_runtime_engine.connect() as conn:
        marker = (
            await conn.execute(text("SELECT run_id FROM public.eaos_test_run_marker"))
        ).scalar_one()
        assert str(marker) == os.environ["EAOS_TEST_RUN_ID"]
        await conn.rollback()

        with pytest.raises(SQLAlchemyError) as insert_exc:
            async with conn.begin():
                await conn.execute(
                    text(
                        "INSERT INTO public.eaos_test_run_marker (run_id) "
                        "VALUES ('f2000000-0000-0000-0000-000000000099')"
                    )
                )
        assert getattr(insert_exc.value.orig, "sqlstate", None) == "42501"
        await conn.rollback()

        with pytest.raises(SQLAlchemyError) as ddl_exc:
            async with conn.begin():
                await conn.execute(text("CREATE TABLE public.f2_forbidden (id int)"))
        assert getattr(ddl_exc.value.orig, "sqlstate", None) == "42501"


async def test_rls_cross_tenant_select_update_insert(pg_runtime_engine) -> None:
    factory = async_sessionmaker(pg_runtime_engine, expire_on_commit=False)
    async for session in _session_with_context(factory, user=USER_A, tenant=TENANT_A):
        rows = (
            (await session.execute(text("SELECT id, tenant_id FROM agents ORDER BY id")))
            .mappings()
            .all()
        )
        assert [row["id"] for row in rows] == [AGENT_A]

        result = await session.execute(
            text("UPDATE agents SET name = 'cross-tenant' WHERE id = :id RETURNING id"),
            {"id": AGENT_B},
        )
        assert result.rowcount == 0

        with pytest.raises(SQLAlchemyError) as exc:
            await session.execute(
                text(
                    "INSERT INTO agents "
                    "(tenant_id, slug, name, description, agent_type, status, "
                    "risk_level, configuration, revision, created_by, updated_by) "
                    "VALUES (:tenant, 'cross-tenant-insert', 'x', '', 'assistant', "
                    "'draft', 'low', '{\"schema_version\": 1}'::jsonb, 1, :user, :user)"
                ),
                {"tenant": TENANT_B, "user": USER_A},
            )
        assert getattr(exc.value.orig, "sqlstate", None) == "42501"


async def test_missing_tenant_context_is_fail_closed(pg_runtime_engine) -> None:
    factory = async_sessionmaker(pg_runtime_engine, expire_on_commit=False)
    async with factory() as session:
        async with session.begin():
            await session.execute(
                text("SELECT set_config('eaos.user_id', :value, true)"),
                {"value": str(USER_A)},
            )
            count = (await session.execute(text("SELECT count(*) FROM agents"))).scalar_one()
            assert count == 0


async def test_uow_context_and_pool_isolation(pg_runtime_engine) -> None:
    factory = async_sessionmaker(pg_runtime_engine, expire_on_commit=False)
    async with factory() as session:
        async with session.begin():
            uow = RequestUnitOfWork(session)
            await uow.set_user_id(USER_A)
            await uow.set_tenant_id(TENANT_A)
            assert (
                await session.execute(text("SELECT current_setting('eaos.tenant_id', true)"))
            ).scalar_one() == str(TENANT_A)
        # A new transaction must not inherit the previous tenant GUC.
        async with session.begin():
            assert (
                await session.execute(text("SELECT current_setting('eaos.tenant_id', true)"))
            ).scalar_one() in (None, "")


async def test_membership_resolver_real_pg(pg_runtime_engine) -> None:
    factory = async_sessionmaker(pg_runtime_engine, expire_on_commit=False)
    async with factory() as session:
        async with session.begin():
            uow = RequestUnitOfWork(session)
            await uow.set_user_id(USER_A)
            context = await MembershipResolver().resolve(
                uow=uow,
                principal=AuthenticatedPrincipal(user_id=USER_A, is_active=True),
                tenant_id=TENANT_A,
            )
            assert context.tenant_id == TENANT_A
            assert context.role is MembershipRole.OWNER
            with pytest.raises(AppError) as exc:
                await MembershipResolver().resolve(
                    uow=uow,
                    principal=AuthenticatedPrincipal(user_id=USER_A, is_active=True),
                    tenant_id=TENANT_B,
                )
            assert exc.value.status_code == 403


async def test_agent_service_crud_etag_lifecycle_rbac(pg_runtime_engine) -> None:
    factory = async_sessionmaker(pg_runtime_engine, expire_on_commit=False)
    owner_context = _context(MembershipRole.OWNER, USER_A, TENANT_A)
    async with factory() as session:
        async with session.begin():
            await session.execute(
                text("SELECT set_config('eaos.user_id', :value, true)"),
                {"value": str(USER_A)},
            )
            await session.execute(
                text("SELECT set_config('eaos.tenant_id', :value, true)"),
                {"value": str(TENANT_A)},
            )
            service = AgentService(session, owner_context, REQUEST_ID)
            created = await service.create_agent(
                slug="f2-created-agent",
                name="F2 Created Agent",
                description="F2 test",
                agent_type="assistant",
                risk_level="low",
                configuration={"schema_version": 1, "tags": ["f2"], "declared_tools": []},
            )
            assert created.status is AgentStatus.DRAFT
            assert created.revision == 1
            events = await service.list_events(created.id)
            assert [event.action for event in events] == [AgentAction.CREATED]
            updated = await service.update_agent(
                created.id,
                expected_revision=1,
                name="F2 Updated Agent",
            )
            assert updated.revision == 2
            with pytest.raises(AgentRevisionConflictError):
                await service.update_agent(
                    created.id,
                    expected_revision=1,
                    name="Stale",
                )
            activated = await service.activate_agent(created.id, expected_revision=2)
            assert activated.status is AgentStatus.ACTIVE

    viewer_context = _context(MembershipRole.VIEWER, USER_A, TENANT_A)
    async with factory() as session:
        async with session.begin():
            service = AgentService(session, viewer_context, REQUEST_ID)
            with pytest.raises(AgentPermissionDeniedError):
                await service.create_agent(
                    slug="f2-viewer-denied",
                    name="Denied",
                    description="",
                    agent_type="assistant",
                    risk_level="low",
                    configuration={"schema_version": 1},
                )
    assert build_etag(3) == '"agent-r3"'
    assert parse_if_match('"agent-r3"') == 3
