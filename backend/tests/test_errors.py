from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.errors import register_exception_handlers


def test_unknown_route_uses_error_envelope(client: TestClient) -> None:
    response = client.get("/api/v1/does-not-exist")

    assert response.status_code == 404
    payload = response.json()
    assert payload["error"]["code"] == "not_found"
    assert "data" not in payload
    assert payload["meta"]["request_id"] == response.headers["X-Request-ID"]


def test_invalid_agent_filter_returns_validation_envelope(authenticated_client: TestClient) -> None:
    response = authenticated_client.get("/api/v1/agents?status=not-a-state")

    assert response.status_code == 422
    payload = response.json()
    assert payload["error"]["code"] == "validation_error"
    assert payload["error"]["details"]["errors"]
    assert all("input" not in item for item in payload["error"]["details"]["errors"])


def test_unhandled_exception_message_is_not_leaked() -> None:
    test_app = FastAPI()
    register_exception_handlers(test_app)

    @test_app.get("/explode")
    async def explode() -> None:
        raise RuntimeError("database password should never appear")

    with TestClient(test_app, raise_server_exceptions=False) as test_client:
        response = test_client.get("/explode")

    assert response.status_code == 500
    body = response.json()
    assert body["error"]["code"] == "internal_error"
    assert "database password" not in body["error"]["message"]
    assert body["meta"]["request_id"] == "unavailable"
