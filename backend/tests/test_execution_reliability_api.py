from __future__ import annotations

import os
import uuid

import httpx
import pytest

pytestmark = pytest.mark.skipif(
    not os.environ.get("EAOS_E2_API_TOKEN"),
    reason="Real-authorized EAOS API test environment is not configured",
)

BASE_URL = os.environ.get("EAOS_E2_API_BASE_URL", "http://127.0.0.1:8000/api/v1")
TOKEN = os.environ.get("EAOS_E2_API_TOKEN", "")
TENANT_ID = os.environ.get("EAOS_E2_API_TENANT_ID", "")


@pytest.fixture
def client() -> httpx.Client:
    with httpx.Client(base_url=BASE_URL, timeout=30) as client:
        yield client


def _headers(*, idempotency_key: str | None = None, tenant: str | None = None) -> dict[str, str]:
    headers = {
        "Authorization": f"Bearer {TOKEN}",
        "X-Tenant-ID": tenant or TENANT_ID,
        "Content-Type": "application/json",
    }
    if idempotency_key is not None:
        headers["Idempotency-Key"] = idempotency_key
    return headers


def _create_agent(client: httpx.Client, *, suffix: str) -> dict[str, object]:
    response = client.post(
        "/agents",
        headers=_headers(),
        json={
            "slug": f"e2a-api-{suffix}-{uuid.uuid4().hex[:8]}",
            "name": f"E2A API {suffix}",
            "description": "E2A HTTP API fixture",
            "agent_type": "assistant",
            "risk_level": "low",
            "config": {"schema_version": 1},
        },
    )
    assert response.status_code == 201, response.text
    return response.json()["data"]


def _activate(client: httpx.Client, agent: dict[str, object]) -> dict[str, object]:
    response = client.post(
        f"/agents/{agent['id']}/activate",
        headers={**_headers(), "If-Match": f'"agent-r{agent["revision"]}"'},
        json={"reason": "E2A API test"},
    )
    assert response.status_code == 200, response.text
    return response.json()["data"]


def _disable(client: httpx.Client, agent: dict[str, object]) -> dict[str, object]:
    response = client.post(
        f"/agents/{agent['id']}/disable",
        headers={**_headers(), "If-Match": f'"agent-r{agent["revision"]}"'},
        json={"reason": "E2A API test"},
    )
    assert response.status_code == 200, response.text
    return response.json()["data"]


def _archive(client: httpx.Client, agent: dict[str, object]) -> dict[str, object]:
    response = client.post(
        f"/agents/{agent['id']}/archive",
        headers={**_headers(), "If-Match": f'"agent-r{agent["revision"]}"'},
        json={"reason": "E2A API test"},
    )
    assert response.status_code == 200, response.text
    return response.json()["data"]


def _execute(
    client: httpx.Client,
    agent_id: str,
    *,
    message: str,
    key: str | None,
) -> httpx.Response:
    return client.post(
        f"/agents/{agent_id}/execute",
        headers=_headers(idempotency_key=key),
        json={"input": {"message": message}},
    )


def test_real_http_idempotency_and_no_secret_leak(client: httpx.Client) -> None:
    agent = _activate(client, _create_agent(client, suffix="idem"))
    key = f"e2a-http-{uuid.uuid4()}"

    first = _execute(client, str(agent["id"]), message="hello", key=key)
    assert first.status_code == 200, first.text
    first_data = first.json()["data"]
    assert first_data["status"] == "succeeded"
    assert first_data["output"]["runtime"] == "deterministic-echo"

    replay = _execute(client, str(agent["id"]), message="hello", key=key)
    assert replay.status_code == 200, replay.text
    assert replay.json()["data"]["id"] == first_data["id"]

    conflict = _execute(client, str(agent["id"]), message="different", key=key)
    assert conflict.status_code == 409, conflict.text

    different_key = _execute(client, str(agent["id"]), message="hello", key=f"{key}-other")
    assert different_key.status_code == 200, different_key.text
    assert different_key.json()["data"]["id"] != first_data["id"]

    no_key = _execute(client, str(agent["id"]), message="hello", key=None)
    assert no_key.status_code == 200, no_key.text
    assert no_key.json()["data"]["id"] != first_data["id"]

    serialized = first.text.lower()
    assert "api_key" not in serialized
    assert "authorization" not in serialized
    assert "secret" not in serialized


def test_real_http_same_key_different_agent_conflicts(client: httpx.Client) -> None:
    first_agent = _activate(client, _create_agent(client, suffix="agent-a"))
    second_agent = _activate(client, _create_agent(client, suffix="agent-b"))
    key = f"e2a-http-agent-{uuid.uuid4()}"

    first = _execute(client, str(first_agent["id"]), message="hello", key=key)
    assert first.status_code == 200, first.text

    second = _execute(client, str(second_agent["id"]), message="hello", key=key)
    assert second.status_code == 409, second.text


def test_real_http_disabled_and_archived_agents_reject_execution(client: httpx.Client) -> None:
    disabled = _activate(client, _create_agent(client, suffix="disabled"))
    disabled = _disable(client, disabled)
    disabled_response = _execute(client, str(disabled["id"]), message="hello", key=None)
    assert disabled_response.status_code == 409, disabled_response.text
    assert disabled_response.json()["error"]["code"] == "agent_not_active"

    archived = _activate(client, _create_agent(client, suffix="archived"))
    archived = _archive(client, archived)
    archived_response = _execute(client, str(archived["id"]), message="hello", key=None)
    assert archived_response.status_code == 409, archived_response.text
    assert archived_response.json()["error"]["code"] == "agent_not_active"


def test_real_http_cross_tenant_cannot_reach_agent(client: httpx.Client) -> None:
    agent = _create_agent(client, suffix="tenant")
    response = client.get(
        f"/agents/{agent['id']}/runs",
        headers=_headers(tenant=str(uuid.uuid4())),
    )
    assert response.status_code == 403, response.text
