from __future__ import annotations

from fastapi.testclient import TestClient

from app.api.deps import get_health_service
from app.main import app
from tests.conftest import StubHealthService


def test_liveness_returns_unified_envelope(client: TestClient) -> None:
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    payload = response.json()
    assert payload["data"]["status"] == "ok"
    assert payload["data"]["service"] == "enterprise-agent-os-api"
    assert payload["data"]["environment"] == "test"
    assert payload["meta"]["request_id"]
    assert payload["meta"]["timestamp"]
    assert response.headers["X-Request-ID"] == payload["meta"]["request_id"]
    assert response.headers["Cache-Control"] == "no-store"
    assert response.headers["X-Content-Type-Options"] == "nosniff"


def test_liveness_ignores_client_correlation_id_and_generates_server_id(client: TestClient) -> None:
    response = client.get("/api/v1/health", headers={"X-Request-ID": "console-test-123"})

    assert response.status_code == 200
    request_id = response.json()["meta"]["request_id"]
    assert request_id != "console-test-123"
    assert len(request_id) == 36
    assert response.headers["X-Request-ID"] == request_id


def test_liveness_ignores_unsafe_correlation_id(client: TestClient) -> None:
    response = client.get("/api/v1/health", headers={"X-Request-ID": "bad id with spaces"})

    assert response.status_code == 200
    assert response.json()["meta"]["request_id"] != "bad id with spaces"
    assert len(response.json()["meta"]["request_id"]) == 36


def test_readiness_reports_real_check_shape_when_ready(
    client: TestClient, ready_health_report
) -> None:
    app.dependency_overrides[get_health_service] = lambda: StubHealthService(ready_health_report)
    try:
        response = client.get("/api/v1/health/ready")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    body = response.json()
    assert body["data"]["status"] == "ready"
    assert [check["name"] for check in body["data"]["checks"]] == [
        "postgresql",
        "redis",
        "opa",
    ]
    assert all(check["status"] == "up" for check in body["data"]["checks"])


def test_readiness_returns_503_with_checks_when_degraded(
    client: TestClient, ready_health_report
) -> None:
    report = ready_health_report.model_copy(
        update={
            "status": "not_ready",
            "checks": [
                *ready_health_report.checks[:2],
                ready_health_report.checks[2].model_copy(
                    update={"status": "down", "detail": "opa did not respond successfully."}
                ),
            ],
        }
    )
    app.dependency_overrides[get_health_service] = lambda: StubHealthService(report)
    try:
        response = client.get("/api/v1/health/ready")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 503
    body = response.json()
    assert body["error"]["code"] == "dependencies_not_ready"
    assert body["error"]["details"]["status"] == "not_ready"
    assert body["error"]["details"]["checks"][2]["status"] == "down"
    assert body["meta"]["request_id"] == response.headers["X-Request-ID"]
