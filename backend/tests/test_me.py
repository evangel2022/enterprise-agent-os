from __future__ import annotations

from collections.abc import AsyncIterator
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
from app.core.jwt_validator import JwtValidationError, VerifiedIdentity
from app.core.security import require_authenticated_principal
from app.domain.models import User
from app.main import app

ISSUER = "http://localhost:8180/realms/enterprise-agent-os-test"
AUDIENCE = "enterprise-agent-os-api"
ACTIVE_USER_ID = UUID("22222222-2222-2222-2222-222222222222")


class FakeValidator:
    def __init__(self, *, subject: str = "subject-active") -> None:
        self.subject = subject
        self.tokens: list[str] = []

    async def validate(self, token: str) -> VerifiedIdentity:
        self.tokens.append(token)
        if token == "good-token":
            return VerifiedIdentity(issuer=ISSUER, subject=self.subject)
        raise JwtValidationError("invalid_signature")


async def _add_user(
    session: AsyncSession,
    *,
    subject: str,
    active: bool = True,
    user_id: UUID | None = None,
) -> User:
    user = User(
        id=user_id or UUID("33333333-3333-3333-3333-333333333333"),
        email=f"{subject}@example.invalid",
        display_name="API Auth Test",
        is_active=active,
        oidc_issuer=ISSUER,
        oidc_subject=subject,
    )
    session.add(user)
    await session.commit()
    return user


def test_me_requires_authentication(client: TestClient) -> None:
    response = client.get("/api/v1/me")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "authentication_required"
    assert response.headers["WWW-Authenticate"] == "Bearer"


def test_business_routes_reject_anonymous_access(client: TestClient) -> None:
    response = client.get("/api/v1/agents")

    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"


def test_health_remains_public(client: TestClient) -> None:
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json()["data"]["status"] == "ok"


def test_me_returns_only_minimal_principal(authenticated_client: TestClient) -> None:
    response = authenticated_client.get("/api/v1/me")

    assert response.status_code == 200
    data = response.json()["data"]
    assert data == {
        "id": "11111111-1111-1111-1111-111111111111",
        "is_active": True,
    }
    serialized = str(response.json())
    assert "email" not in serialized
    assert "oidc_subject" not in serialized
    assert "oidc_issuer" not in serialized
    assert "access_token" not in serialized


@pytest.mark.asyncio
async def test_unknown_local_user_is_403_without_jit(
    client: TestClient,
    sqlite_session: AsyncSession,
) -> None:
    validator = FakeValidator(subject="not-provisioned")
    original_validator = app.state.jwt_validator
    app.state.jwt_validator = validator

    async def session_override() -> AsyncIterator[AsyncSession]:
        yield sqlite_session

    app.dependency_overrides[get_db_session] = session_override
    try:
        response = client.get(
            "/api/v1/me",
            headers={"Authorization": "Bearer good-token"},
        )
        before = await sqlite_session.scalar(select(func.count()).select_from(User))
    finally:
        app.dependency_overrides.pop(get_db_session, None)
        app.state.jwt_validator = original_validator

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "user_not_provisioned"
    assert before == 0


@pytest.mark.asyncio
async def test_active_local_user_is_accepted(
    client: TestClient,
    sqlite_session: AsyncSession,
) -> None:
    await _add_user(sqlite_session, subject="subject-active", user_id=ACTIVE_USER_ID)
    validator = FakeValidator(subject="subject-active")
    original_validator = app.state.jwt_validator
    app.state.jwt_validator = validator

    async def session_override() -> AsyncIterator[AsyncSession]:
        yield sqlite_session

    app.dependency_overrides[get_db_session] = session_override
    try:
        response = client.get(
            "/api/v1/me",
            headers={"Authorization": "Bearer good-token"},
        )
    finally:
        app.dependency_overrides.pop(get_db_session, None)
        app.state.jwt_validator = original_validator

    assert response.status_code == 200
    assert response.json()["data"] == {
        "id": str(ACTIVE_USER_ID),
        "is_active": True,
    }


@pytest.mark.asyncio
async def test_inactive_local_user_is_403(
    client: TestClient,
    sqlite_session: AsyncSession,
) -> None:
    await _add_user(sqlite_session, subject="subject-inactive", active=False)
    validator = FakeValidator(subject="subject-inactive")
    original_validator = app.state.jwt_validator
    app.state.jwt_validator = validator

    async def session_override() -> AsyncIterator[AsyncSession]:
        yield sqlite_session

    app.dependency_overrides[get_db_session] = session_override
    try:
        response = client.get(
            "/api/v1/me",
            headers={"Authorization": "Bearer good-token"},
        )
    finally:
        app.dependency_overrides.pop(get_db_session, None)
        app.state.jwt_validator = original_validator

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "user_not_provisioned"


def test_invalid_token_is_401_with_challenge(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    validator = FakeValidator()
    monkeypatch.setattr(app.state, "jwt_validator", validator)

    response = client.get(
        "/api/v1/me",
        headers={"Authorization": "Bearer invalid-token"},
    )

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "invalid_token"
    assert response.headers["WWW-Authenticate"] == 'Bearer error="invalid_token"'


def test_missing_oidc_configuration_fails_closed(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(app.state, "jwt_validator", None)
    original_override = app.dependency_overrides.get(require_authenticated_principal)
    if original_override is not None:
        app.dependency_overrides.pop(require_authenticated_principal, None)
    try:
        response = client.get(
            "/api/v1/me",
            headers={"Authorization": "Bearer any-token"},
        )
    finally:
        if original_override is not None:
            app.dependency_overrides[require_authenticated_principal] = original_override

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "authentication_unavailable"


def test_no_user_directory_route(authenticated_client: TestClient) -> None:
    response = authenticated_client.get("/api/v1/users")

    assert response.status_code == 404
