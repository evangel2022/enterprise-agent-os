from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

from app.core.middleware import RequestContextMiddleware


def test_request_id_is_server_generated_and_client_value_is_not_audit_id() -> None:
    test_app = FastAPI()
    test_app.add_middleware(RequestContextMiddleware)

    @test_app.get("/")
    async def read(request: Request) -> dict[str, str]:
        return {"request_id": request.state.request_id}

    with TestClient(test_app) as client:
        response = client.get("/", headers={"X-Request-ID": "client-forged-id"})

    assert response.status_code == 200
    assert response.json()["request_id"] != "client-forged-id"
    assert response.headers["X-Request-ID"] == response.json()["request_id"]


def test_openapi_contains_persistent_agent_routes() -> None:
    from app.main import app

    paths = app.openapi()["paths"]
    expected = {
        "/api/v1/agents",
        "/api/v1/agents/{agent_id}",
        "/api/v1/agents/{agent_id}/activate",
        "/api/v1/agents/{agent_id}/disable",
        "/api/v1/agents/{agent_id}/archive",
        "/api/v1/agents/{agent_id}/restore",
        "/api/v1/agents/{agent_id}/events",
        "/api/v1/agents/{agent_id}/execute",
        "/api/v1/agents/{agent_id}/runs",
    }
    assert expected <= set(paths)
    assert "post" in paths["/api/v1/agents"]
    assert "patch" in paths["/api/v1/agents/{agent_id}"]
    execute_operation = paths["/api/v1/agents/{agent_id}/execute"]["post"]
    execute_headers = {
        parameter.get("name")
        for parameter in execute_operation.get("parameters", [])
        if parameter.get("in") == "header"
    }
    assert "Idempotency-Key" in execute_headers
    assert "post" in paths["/api/v1/agents/{agent_id}/execute"]
    assert "get" in paths["/api/v1/agents/{agent_id}/runs"]
