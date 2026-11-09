from __future__ import annotations

import os

import asyncpg
import pytest

pytestmark = pytest.mark.skipif(
    not os.environ.get("EAOS_E2_TEST_PG")
    or not os.environ.get("APP_DB_PASSWORD")
    or not os.environ.get("RECOVERY_DB_PASSWORD"),
    reason="Real PostgreSQL recovery-role harness is not configured",
)

HOST = os.environ.get("POSTGRES_HOST", "127.0.0.1")
PORT = int(os.environ.get("POSTGRES_PORT", "5432"))
DATABASE = os.environ.get("POSTGRES_DB", "enterprise_agent_os")


async def _connect(user: str, password: str) -> asyncpg.Connection:
    return await asyncpg.connect(
        host=HOST,
        port=PORT,
        database=DATABASE,
        user=user,
        password=password,
    )


@pytest.mark.asyncio
async def test_recovery_privilege_boundary() -> None:
    app = await _connect("eaos_app", os.environ["APP_DB_PASSWORD"])
    worker = await _connect("eaos_recovery", os.environ["RECOVERY_DB_PASSWORD"])
    try:
        app_exec = await app.fetchval(
            "SELECT has_function_privilege("
            "'eaos_app','public.recover_stale_execution_runs()','EXECUTE')"
        )
        worker_exec = await worker.fetchval(
            "SELECT has_function_privilege("
            "'eaos_recovery','public.recover_stale_execution_runs()','EXECUTE')"
        )
        public_exec = await worker.fetchval(
            "SELECT has_function_privilege("
            "'public','public.recover_stale_execution_runs()','EXECUTE')"
        )
        assert app_exec is False
        assert worker_exec is True
        assert public_exec is False

        worker_select = await worker.fetchval(
            "SELECT has_table_privilege('eaos_recovery','public.execution_runs','SELECT')"
        )
        worker_update = await worker.fetchval(
            "SELECT has_table_privilege('eaos_recovery','public.execution_runs','UPDATE')"
        )
        assert worker_select is False
        assert worker_update is False

        app_is_worker = await worker.fetchval(
            "SELECT pg_has_role('eaos_app','eaos_recovery','MEMBER')"
        )
        worker_is_app = await worker.fetchval(
            "SELECT pg_has_role('eaos_recovery','eaos_app','MEMBER')"
        )
        assert app_is_worker is False
        assert worker_is_app is False

        metadata = await worker.fetchrow(
            """
            SELECT p.pronargs,
                   pg_get_userbyid(p.proowner) AS function_owner,
                   p.prosecdef,
                   p.proconfig
            FROM pg_proc p
            WHERE p.oid = 'public.recover_stale_execution_runs()'::regprocedure
            """
        )
        assert metadata is not None
        assert metadata["pronargs"] == 0
        assert metadata["function_owner"] == "eaos_recovery_owner"
        assert metadata["prosecdef"] is True
        assert "search_path=pg_catalog, public" in (metadata["proconfig"] or [])

        roles = {
            row["rolname"]: row
            for row in await worker.fetch(
                """
                SELECT rolname, rolsuper, rolcreaterole, rolcanlogin, rolbypassrls
                FROM pg_roles
                WHERE rolname IN ('eaos_recovery_owner','eaos_recovery','eaos_app')
                """
            )
        }
        owner = roles["eaos_recovery_owner"]
        worker_role = roles["eaos_recovery"]
        assert owner["rolsuper"] is False
        assert owner["rolcreaterole"] is False
        assert owner["rolcanlogin"] is False
        assert owner["rolbypassrls"] is False
        assert worker_role["rolsuper"] is False
        assert worker_role["rolcreaterole"] is False
        assert worker_role["rolcanlogin"] is True
        assert worker_role["rolbypassrls"] is False

        table_owner = await worker.fetchval(
            "SELECT pg_get_userbyid(relowner) FROM pg_class "
            "WHERE oid = 'public.execution_runs'::regclass"
        )
        assert table_owner != "eaos_recovery_owner"

        # EXECUTE is enough to run the function, but the worker must not read or
        # modify the recovery table directly.
        with pytest.raises(asyncpg.InsufficientPrivilegeError):
            await worker.execute("SELECT count(*) FROM public.execution_runs")
    finally:
        await app.close()
        await worker.close()


@pytest.mark.asyncio
async def test_app_cannot_execute_recovery_function() -> None:
    app = await _connect("eaos_app", os.environ["APP_DB_PASSWORD"])
    try:
        with pytest.raises(asyncpg.InsufficientPrivilegeError):
            await app.execute("SELECT * FROM public.recover_stale_execution_runs()")
    finally:
        await app.close()
