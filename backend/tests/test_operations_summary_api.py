from __future__ import annotations

import os
import uuid
from datetime import UTC, datetime, timedelta

import asyncpg
import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.core.tenancy import TenantContext
from app.services.operations_service import OperationsSummaryService

pytestmark = pytest.mark.skipif(
    not os.environ.get("EAOS_E4_API_TOKEN")
    or not os.environ.get("APP_DB_PASSWORD"),
    reason="Real EAOS E4 API/PostgreSQL harness is not configured",
)

BASE_URL = os.environ.get("EAOS_E4_API_BASE_URL", "http://127.0.0.1:8000/api/v1")
TOKEN = os.environ.get("EAOS_E4_API_TOKEN", "")
NO_READ_TOKEN = os.environ.get("EAOS_E4_NO_READ_TOKEN", "")
TENANT_ID = os.environ.get("EAOS_E4_API_TENANT_ID", "")
USER_ID = os.environ.get("EAOS_E4_API_USER_ID", "")
AGENT_ID = os.environ.get("EAOS_E4_API_AGENT_ID", "")
HOST = os.environ.get("POSTGRES_HOST", "127.0.0.1")
PORT = int(os.environ.get("POSTGRES_PORT", "5432"))
DATABASE = os.environ.get("POSTGRES_DB", "enterprise_agent_os")
APP_USER = os.environ.get("APP_DB_USER", "eaos_app")


def _headers(*, token: str | None = None) -> dict[str, str]:
    return {
        "Authorization": f"Bearer {token or TOKEN}",
        "X-Tenant-ID": TENANT_ID,
    }


async def _connect() -> asyncpg.Connection:
    return await asyncpg.connect(
        host=HOST,
        port=PORT,
        database=DATABASE,
        user=APP_USER,
        password=os.environ["APP_DB_PASSWORD"],
    )


async def _seed_run(
    *,
    status: str,
    age: timedelta,
    error_code: str | None = None,
) -> None:
    run_id = uuid.uuid4()
    created_at = datetime.now(UTC) - age
    conn = await _connect()
    try:
        async with conn.transaction():
            await conn.execute(
                "SELECT set_config('eaos.user_id', $1, true)",
                USER_ID,
            )
            await conn.execute(
                "SELECT set_config('eaos.tenant_id', $1, true)",
                TENANT_ID,
            )
            await conn.execute(
                """
                INSERT INTO execution_runs
                    (id, tenant_id, agent_id, agent_revision, actor_user_id,
                     request_id, trace_id, status, input, provider, model,
                     created_at, started_at, completed_at)
                VALUES ($1, $2, $3, 15, $4, $5, $6, 'queued', '{}'::jsonb,
                        'test', 'test-runtime', $7, NULL, NULL)
                """,
                run_id,
                uuid.UUID(TENANT_ID),
                uuid.UUID(AGENT_ID),
                uuid.UUID(USER_ID),
                f"e4-{run_id}",
                uuid.uuid4(),
                created_at,
            )
            if status in {"running", "succeeded", "failed"}:
                await conn.execute(
                    "UPDATE execution_runs SET status='running', started_at=$2 WHERE id=$1",
                    run_id,
                    created_at,
                )
            if status == "succeeded":
                await conn.execute(
                    "UPDATE execution_runs SET status='succeeded', output='{}'::jsonb, "
                    "completed_at=$2 WHERE id=$1",
                    run_id,
                    created_at + timedelta(seconds=1),
                )
            elif status == "failed":
                await conn.execute(
                    "UPDATE execution_runs SET status='failed', "
                    "error=jsonb_build_object('code', $2::text, 'message', 'E4 fixture'), "
                    "completed_at=$3 WHERE id=$1",
                    run_id,
                    error_code or "fixture_failure",
                    created_at + timedelta(seconds=1),
                )
    finally:
        await conn.close()


async def _aggregate_from_db(start: datetime, end: datetime) -> dict[str, object]:
    conn = await _connect()
    try:
        async with conn.transaction():
            await conn.execute(
                "SELECT set_config('eaos.user_id', $1, true)",
                USER_ID,
            )
            await conn.execute(
                "SELECT set_config('eaos.tenant_id', $1, true)",
                TENANT_ID,
            )
            agent_rows = await conn.fetch(
                "SELECT status, count(*)::int AS count FROM agents "
                "WHERE tenant_id=$1 GROUP BY status",
                uuid.UUID(TENANT_ID),
            )
            run_rows = await conn.fetch(
                """
                SELECT status, count(*)::int AS count,
                       count(*) FILTER (
                         WHERE status='failed'
                           AND error->>'code'='execution_interrupted_outcome_unknown'
                       )::int AS unknown_outcome,
                       count(*) FILTER (
                         WHERE status='failed'
                           AND error->>'code'='execution_interrupted_before_dispatch'
                       )::int AS before_dispatch
                FROM execution_runs
                WHERE tenant_id=$1 AND created_at >= $2 AND created_at < $3
                GROUP BY status
                """,
                uuid.UUID(TENANT_ID),
                start,
                end,
            )
            trend_rows = await conn.fetch(
                """
                SELECT (date_trunc('day', created_at AT TIME ZONE 'UTC'))::date AS bucket,
                       count(*)::int AS total,
                       count(*) FILTER (WHERE status='succeeded')::int AS succeeded,
                       count(*) FILTER (WHERE status='failed')::int AS failed,
                       count(*) FILTER (
                         WHERE status='failed'
                           AND error->>'code'='execution_interrupted_outcome_unknown'
                       )::int AS unknown_outcome,
                       count(*) FILTER (
                         WHERE status='failed'
                           AND error->>'code'='execution_interrupted_before_dispatch'
                       )::int AS before_dispatch
                FROM execution_runs
                WHERE tenant_id=$1 AND created_at >= $2 AND created_at < $3
                GROUP BY bucket ORDER BY bucket
                """,
                uuid.UUID(TENANT_ID),
                start,
                end,
            )
            return {
                "agents": {str(row["status"]): int(row["count"]) for row in agent_rows},
                "runs": [dict(row) for row in run_rows],
                "trend": [dict(row) for row in trend_rows],
            }
    finally:
        await conn.close()


@pytest.mark.asyncio
async def test_summary_counts_rates_boundaries_and_trend() -> None:
    # 7d includes the recent rows; 30d additionally includes the 8d and 29d rows.
    await _seed_run(status="queued", age=timedelta(days=8))
    await _seed_run(status="queued", age=timedelta(hours=7))
    await _seed_run(status="succeeded", age=timedelta(days=29))
    await _seed_run(
        status="failed",
        age=timedelta(hours=2),
        error_code="execution_interrupted_outcome_unknown",
    )
    await _seed_run(
        status="failed",
        age=timedelta(hours=3),
        error_code="execution_interrupted_before_dispatch",
    )
    await _seed_run(
        status="failed",
        age=timedelta(hours=4),
        error_code="fixture_failure",
    )
    await _seed_run(status="succeeded", age=timedelta(hours=5))
    await _seed_run(status="running", age=timedelta(hours=6))

    with httpx.Client(base_url=BASE_URL, timeout=30) as client:
        response = client.get(
            "/operations/summary",
            headers=_headers(),
            params={"window": "7d"},
        )
        assert response.status_code == 200, response.text
        data = response.json()["data"]
        assert data["window"] == "7d"
        assert data["generated_at"]
        assert data["window_start"] < data["window_end"]

        start = datetime.fromisoformat(data["window_start"].replace("Z", "+00:00"))
        end = datetime.fromisoformat(data["window_end"].replace("Z", "+00:00"))
        expected = await _aggregate_from_db(start, end)

        agents = data["agents"]
        for status in ("draft", "active", "disabled", "archived"):
            assert agents[status] == expected["agents"].get(status, 0)
        assert agents["total"] == sum(
            expected["agents"].get(status, 0)
            for status in ("draft", "active", "disabled", "archived")
        )

        expected_status: dict[str, int] = {}
        expected_unknown = 0
        expected_before = 0
        for row in expected["runs"]:
            expected_status[str(row["status"])] = int(row["count"])
            expected_unknown += int(row["unknown_outcome"])
            expected_before += int(row["before_dispatch"])
        runs = data["runs"]
        for status in ("queued", "running", "succeeded", "failed"):
            assert runs[status] == expected_status.get(status, 0)
        assert runs["total"] == sum(expected_status.values())
        assert runs["unknown_outcome"] == expected_unknown
        assert runs["before_dispatch_interrupted"] == expected_before
        assert runs["other_failed"] == max(
            0,
            runs["failed"] - expected_unknown - expected_before,
        )
        assert runs["terminal_total"] == runs["succeeded"] + runs["failed"]
        assert runs["rate_denominator"] == "succeeded + failed"
        if runs["terminal_total"]:
            assert runs["success_rate"] == pytest.approx(
                runs["succeeded"] / runs["terminal_total"]
            )
            assert runs["failure_rate"] == pytest.approx(
                runs["failed"] / runs["terminal_total"]
            )
        else:
            assert runs["success_rate"] is None
            assert runs["failure_rate"] is None

        assert sum(bucket["total"] for bucket in data["trend"]) == runs["total"]
        expected_trend = {
            row["bucket"].isoformat(): {
                "total": int(row["total"]),
                "succeeded": int(row["succeeded"]),
                "failed": int(row["failed"]),
                "unknown_outcome": int(row["unknown_outcome"]),
                "before_dispatch_interrupted": int(row["before_dispatch"]),
            }
            for row in expected["trend"]
        }
        for bucket in data["trend"]:
            expected_bucket = expected_trend.get(
                bucket["date"],
                {
                    "total": 0,
                    "succeeded": 0,
                    "failed": 0,
                    "unknown_outcome": 0,
                    "before_dispatch_interrupted": 0,
                },
            )
            for key, value in expected_bucket.items():
                assert bucket[key] == value
        assert all(
            bucket["unknown_outcome"] <= bucket["failed"]
            and bucket["before_dispatch_interrupted"] <= bucket["failed"]
            for bucket in data["trend"]
        )

        response_30d = client.get(
            "/operations/summary",
            headers=_headers(),
            params={"window": "30d"},
        )
        assert response_30d.status_code == 200, response_30d.text
        data_30d = response_30d.json()["data"]
        assert data_30d["window"] == "30d"
        assert data_30d["window_start"] < data["window_start"]
        assert data_30d["runs"]["total"] >= runs["total"]
        assert len(data_30d["trend"]) >= len(data["trend"])

        invalid_window = client.get(
            "/operations/summary",
            headers=_headers(),
            params={"window": "1d"},
        )
        assert invalid_window.status_code == 422, invalid_window.text

        missing_tenant = client.get(
            "/operations/summary",
            headers={"Authorization": f"Bearer {TOKEN}"},
        )
        assert missing_tenant.status_code in {400, 403}, missing_tenant.text

        missing_auth = client.get("/operations/summary")
        assert missing_auth.status_code == 401, missing_auth.text

        if NO_READ_TOKEN:
            forbidden = client.get(
                "/operations/summary",
                headers=_headers(token=NO_READ_TOKEN),
            )
            assert forbidden.status_code == 403, forbidden.text


@pytest.mark.asyncio
async def test_summary_zero_terminal_rates_are_null() -> None:
    engine = create_async_engine(
        f"postgresql+asyncpg://{APP_USER}:{os.environ['APP_DB_PASSWORD']}"
        f"@{HOST}:{PORT}/{DATABASE}",
        pool_pre_ping=True,
    )
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with session_factory() as session:
            async with session.begin():
                await session.execute(
                    text("SELECT set_config('eaos.user_id', :value, true)"),
                    {"value": USER_ID},
                )
                await session.execute(
                    text("SELECT set_config('eaos.tenant_id', :value, true)"),
                    {"value": TENANT_ID},
                )
                context = TenantContext(
                    user_id=uuid.UUID(USER_ID),
                    tenant_id=uuid.UUID(TENANT_ID),
                    membership_id=uuid.uuid4(),
                    role="owner",
                )
                future = datetime.now(UTC) + timedelta(days=3650)
                data = await OperationsSummaryService(
                    session,
                    context,
                    now=future,
                ).summary("7d")
                assert data["runs"]["total"] == 0
                assert data["runs"]["terminal_total"] == 0
                assert data["runs"]["success_rate"] is None
                assert data["runs"]["failure_rate"] is None
                assert all(bucket["total"] == 0 for bucket in data["trend"])

                empty_tenant = uuid.uuid4()
                await session.execute(
                    text("SELECT set_config('eaos.tenant_id', :value, true)"),
                    {"value": str(empty_tenant)},
                )
                empty_context = TenantContext(
                    user_id=uuid.UUID(USER_ID),
                    tenant_id=empty_tenant,
                    membership_id=uuid.uuid4(),
                    role="owner",
                )
                empty = await OperationsSummaryService(
                    session,
                    empty_context,
                    now=datetime.now(UTC),
                ).summary("7d")
                assert empty["agents"]["total"] == 0
                assert empty["runs"]["total"] == 0
                assert empty["runs"]["success_rate"] is None
                assert all(bucket["total"] == 0 for bucket in empty["trend"])
    finally:
        await engine.dispose()
