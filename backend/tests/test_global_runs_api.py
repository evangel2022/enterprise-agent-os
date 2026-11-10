from __future__ import annotations

import asyncio
import os
import uuid
from datetime import UTC, datetime, timedelta

import asyncpg
import httpx
import pytest

pytestmark = pytest.mark.skipif(
    not os.environ.get("EAOS_E3_API_TOKEN")
    or not os.environ.get("APP_DB_PASSWORD"),
    reason="Real-authorized EAOS E3 API/PostgreSQL harness is not configured",
)

BASE_URL = os.environ.get("EAOS_E3_API_BASE_URL", "http://127.0.0.1:8000/api/v1")
TOKEN = os.environ.get("EAOS_E3_API_TOKEN", "")
TENANT_ID = os.environ.get("EAOS_E3_API_TENANT_ID", "")
USER_ID = os.environ.get("EAOS_E3_API_USER_ID", "")

HOST = os.environ.get("POSTGRES_HOST", "127.0.0.1")
PORT = int(os.environ.get("POSTGRES_PORT", "5432"))
DATABASE = os.environ.get("POSTGRES_DB", "enterprise_agent_os")
APP_USER = os.environ.get("APP_DB_USER", "eaos_app")


def _headers(*, token: str | None = None) -> dict[str, str]:
    return {
        "Authorization": f"Bearer {token or TOKEN}",
        "X-Tenant-ID": TENANT_ID,
        "Content-Type": "application/json",
    }


def _create_agent(client: httpx.Client, suffix: str) -> dict[str, object]:
    response = client.post(
        "/agents",
        headers=_headers(),
        json={
            "slug": f"e3-runs-{suffix}-{uuid.uuid4().hex[:8]}",
            "name": f"E3 Runs {suffix}",
            "description": "E3 global runs API fixture",
            "agent_type": "assistant",
            "risk_level": "low",
            "config": {"schema_version": 1},
        },
    )
    assert response.status_code == 201, response.text
    return response.json()["data"]


async def _connect() -> asyncpg.Connection:
    return await asyncpg.connect(
        host=HOST,
        port=PORT,
        database=DATABASE,
        user=APP_USER,
        password=os.environ["APP_DB_PASSWORD"],
    )


async def _seed_run_async(
    *,
    agent_id: str,
    status: str,
    offset_seconds: int,
    status_code: str | None = None,
) -> str:
    run_id = uuid.uuid4()
    created_at = datetime.now(UTC) - timedelta(seconds=offset_seconds)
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
                VALUES ($1, $2, $3, 1, $4, $5, $6, 'queued', '{}'::jsonb,
                        'test', 'test-runtime', $7, NULL, NULL)
                """,
                run_id,
                uuid.UUID(TENANT_ID),
                uuid.UUID(agent_id),
                uuid.UUID(USER_ID),
                f"e3-{run_id}",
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
                    "error=jsonb_build_object('code', $2::text, 'message', 'fixture failure'), "
                    "completed_at=$3 WHERE id=$1",
                    run_id,
                    status_code or "fixture_failure",
                    created_at + timedelta(seconds=1),
                )
    finally:
        await conn.close()
    return str(run_id)


def _seed_run(**kwargs: object) -> str:
    return asyncio.run(_seed_run_async(**kwargs))


@pytest.fixture
def client() -> httpx.Client:
    with httpx.Client(base_url=BASE_URL, timeout=30) as client:
        yield client


def test_global_list_filters_agents_status_and_cursor(client: httpx.Client) -> None:
    agent_a = _create_agent(client, "a")
    agent_b = _create_agent(client, "b")
    # Created in a deliberate order; the API must sort created_at DESC, id DESC.
    a_queued = _seed_run(agent_id=str(agent_a["id"]), status="queued", offset_seconds=40)
    a_failed = _seed_run(
        agent_id=str(agent_a["id"]),
        status="failed",
        offset_seconds=30,
        status_code="execution_interrupted_outcome_unknown",
    )
    a_succeeded = _seed_run(
        agent_id=str(agent_a["id"]),
        status="succeeded",
        offset_seconds=20,
    )
    b_succeeded = _seed_run(
        agent_id=str(agent_b["id"]),
        status="succeeded",
        offset_seconds=10,
    )

    all_response = client.get("/runs", headers=_headers(), params={"page_size": 100})
    assert all_response.status_code == 200, all_response.text
    all_items = all_response.json()["data"]["items"]
    by_id = {item["id"]: item for item in all_items}
    assert {a_queued, a_failed, a_succeeded, b_succeeded} <= set(by_id)
    assert by_id[a_failed]["error"]["code"] == "execution_interrupted_outcome_unknown"
    assert by_id[a_succeeded]["status"] == "succeeded"
    foreign_run_id = os.environ.get("EAOS_E3_FOREIGN_RUN_ID")
    if foreign_run_id:
        assert foreign_run_id not in by_id

    agent_a_response = client.get(
        "/runs",
        headers=_headers(),
        params={"agent_id": str(agent_a["id"]), "page_size": 100},
    )
    assert agent_a_response.status_code == 200, agent_a_response.text
    assert {
        item["agent_id"] for item in agent_a_response.json()["data"]["items"]
    } == {str(agent_a["id"])}

    succeeded_response = client.get(
        "/runs",
        headers=_headers(),
        params={"status": "succeeded", "page_size": 100},
    )
    assert succeeded_response.status_code == 200, succeeded_response.text
    succeeded_items = succeeded_response.json()["data"]["items"]
    assert {item["status"] for item in succeeded_items} == {"succeeded"}
    assert {a_succeeded, b_succeeded} <= {item["id"] for item in succeeded_items}

    failed_response = client.get(
        "/runs",
        headers=_headers(),
        params={"agent_id": str(agent_a["id"]), "status": "failed", "page_size": 100},
    )
    assert failed_response.status_code == 200, failed_response.text
    failed_items = failed_response.json()["data"]["items"]
    assert failed_items
    assert {item["status"] for item in failed_items} == {"failed"}
    assert {item["agent_id"] for item in failed_items} == {str(agent_a["id"])}

    page_one = client.get(
        "/runs",
        headers=_headers(),
        params={"agent_id": str(agent_a["id"]), "page_size": 2},
    )
    assert page_one.status_code == 200, page_one.text
    page_one_data = page_one.json()["data"]
    assert len(page_one_data["items"]) == 2
    assert page_one_data["has_more"] is True
    assert page_one_data["next_cursor"]

    page_two = client.get(
        "/runs",
        headers=_headers(),
        params={
            "agent_id": str(agent_a["id"]),
            "page_size": 2,
            "cursor": page_one_data["next_cursor"],
        },
    )
    assert page_two.status_code == 200, page_two.text
    page_two_data = page_two.json()["data"]
    first_ids = {item["id"] for item in page_one_data["items"]}
    second_ids = {item["id"] for item in page_two_data["items"]}
    assert first_ids.isdisjoint(second_ids)
    assert {a_queued, a_failed, a_succeeded} <= first_ids | second_ids


def test_global_list_validation_and_cursor_errors(client: httpx.Client) -> None:
    for page_size in (0, 101):
        response = client.get(
            "/runs",
            headers=_headers(),
            params={"page_size": page_size},
        )
        assert response.status_code == 422, response.text

    invalid_cursor = client.get(
        "/runs",
        headers=_headers(),
        params={"cursor": "not-a-valid-cursor"},
    )
    assert invalid_cursor.status_code == 400, invalid_cursor.text
    assert invalid_cursor.json()["error"]["code"] == "invalid_cursor"


def test_run_detail_and_foreign_run_404(client: httpx.Client) -> None:
    agent = _create_agent(client, "detail")
    run_id = _seed_run(
        agent_id=str(agent["id"]),
        status="failed",
        offset_seconds=5,
        status_code="execution_interrupted_before_dispatch",
    )

    response = client.get(f"/runs/{run_id}", headers=_headers())
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["id"] == run_id
    assert data["error"]["code"] == "execution_interrupted_before_dispatch"

    missing = client.get(f"/runs/{uuid.uuid4()}", headers=_headers())
    assert missing.status_code == 404, missing.text
    assert missing.json()["error"]["code"] == "run_not_found"

    foreign_run_id = os.environ.get("EAOS_E3_FOREIGN_RUN_ID")
    if foreign_run_id:
        foreign = client.get(f"/runs/{foreign_run_id}", headers=_headers())
        assert foreign.status_code == 404, foreign.text
        assert foreign.json()["error"]["code"] == "run_not_found"


def test_runs_require_agent_read(client: httpx.Client) -> None:
    token = os.environ.get("EAOS_E3_NO_READ_TOKEN")
    if not token:
        pytest.skip("No-read OIDC token is not configured")
    response = client.get("/runs", headers=_headers(token=token))
    assert response.status_code == 403, response.text
    assert response.json()["error"]["code"] in {"forbidden", "user_not_provisioned"}
