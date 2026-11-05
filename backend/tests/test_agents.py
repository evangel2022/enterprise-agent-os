from __future__ import annotations

from fastapi.testclient import TestClient


def test_lists_seed_agents_and_labels_source(authenticated_client: TestClient) -> None:
    response = authenticated_client.get("/api/v1/agents")

    assert response.status_code == 200
    body = response.json()
    data = body["data"]
    assert data["registry_total"] == 6
    assert data["total"] == 6
    assert data["source"] == "seed"
    assert "Read-only Phase 1-A seed inventory" in data["notice"]
    assert all(agent["source"] == "seed" for agent in data["items"])
    assert all(agent["read_only"] is True for agent in data["items"])


def test_filters_seed_agents_by_status(authenticated_client: TestClient) -> None:
    response = authenticated_client.get("/api/v1/agents", params={"status": "active"})

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["total"] == 3
    assert data["registry_total"] == 6
    assert {agent["status"] for agent in data["items"]} == {"active"}


def test_searches_seed_agents_across_declared_metadata(authenticated_client: TestClient) -> None:
    response = authenticated_client.get("/api/v1/agents", params={"search": "reconciliation"})

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["total"] == 1
    assert data["items"][0]["id"] == "invoice-reconciliation"


def test_returns_agent_detail_from_real_api(authenticated_client: TestClient) -> None:
    response = authenticated_client.get("/api/v1/agents/policy-research")

    assert response.status_code == 200
    payload = response.json()["data"]
    agent = payload["agent"]
    assert payload["source"] == "seed"
    assert agent["id"] == "policy-research"
    assert agent["read_only"] is True
    assert len(agent["declared_tools"]) == 3
    assert response.headers["X-Content-Type-Options"] == "nosniff"


def test_unknown_seed_agent_returns_structured_404(authenticated_client: TestClient) -> None:
    response = authenticated_client.get("/api/v1/agents/not-in-the-seed")

    assert response.status_code == 404
    body = response.json()
    assert body["error"]["code"] == "agent_not_found"
    assert "Phase 1-A seed inventory" in body["error"]["message"]
