from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.uow import get_request_uow
from app.domain.models import (
    MembershipRole,
    MembershipStatus,
    Tenant,
    TenantMembership,
    TenantStatus,
    User,
)
from app.main import app

PRINCIPAL_ID = UUID("11111111-1111-1111-1111-111111111111")
OTHER_USER_ID = UUID("99999999-9999-9999-9999-999999999999")


class _Uow:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def set_user_id(self, user_id: UUID) -> None:
        return None

    async def set_tenant_id(self, tenant_id: UUID) -> None:
        return None


async def _seed(session: AsyncSession) -> None:
    principal = User(
        id=PRINCIPAL_ID,
        email="principal@example.invalid",
        display_name="Principal",
        is_active=True,
        oidc_issuer="https://issuer.example",
        oidc_subject="principal",
    )
    other = User(
        id=OTHER_USER_ID,
        email="other@example.invalid",
        display_name="Other",
        is_active=True,
        oidc_issuer="https://issuer.example",
        oidc_subject="other",
    )
    alpha = Tenant(
        id=UUID("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa1"),
        slug="alpha",
        name="Alpha",
        status=TenantStatus.ACTIVE,
    )
    beta = Tenant(
        id=UUID("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa2"),
        slug="beta",
        name="Beta",
        status=TenantStatus.ACTIVE,
    )
    suspended = Tenant(
        id=UUID("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa3"),
        slug="suspended",
        name="Suspended",
        status=TenantStatus.ACTIVE,
    )
    revoked = Tenant(
        id=UUID("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa4"),
        slug="revoked",
        name="Revoked",
        status=TenantStatus.ACTIVE,
    )
    suspended_tenant = Tenant(
        id=UUID("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa5"),
        slug="suspended-tenant",
        name="Suspended Tenant",
        status=TenantStatus.SUSPENDED,
    )
    other_tenant = Tenant(
        id=UUID("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa6"),
        slug="other-private",
        name="Other Private",
        status=TenantStatus.ACTIVE,
    )
    session.add_all(
        [
            principal,
            other,
            alpha,
            beta,
            suspended,
            revoked,
            suspended_tenant,
            other_tenant,
        ]
    )
    await session.flush()
    session.add_all(
        [
            TenantMembership(
                id=UUID("bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbb1"),
                tenant_id=alpha.id,
                user_id=principal.id,
                role=MembershipRole.OWNER,
                status=MembershipStatus.ACTIVE,
            ),
            TenantMembership(
                id=UUID("bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbb2"),
                tenant_id=beta.id,
                user_id=principal.id,
                role=MembershipRole.VIEWER,
                status=MembershipStatus.ACTIVE,
            ),
            TenantMembership(
                id=UUID("bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbb3"),
                tenant_id=suspended.id,
                user_id=principal.id,
                role=MembershipRole.OPERATOR,
                status=MembershipStatus.SUSPENDED,
            ),
            TenantMembership(
                id=UUID("bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbb4"),
                tenant_id=revoked.id,
                user_id=principal.id,
                role=MembershipRole.AUDITOR,
                status=MembershipStatus.REVOKED,
                revoked_at=datetime.now(UTC),
            ),
            TenantMembership(
                id=UUID("bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbb5"),
                tenant_id=suspended_tenant.id,
                user_id=principal.id,
                role=MembershipRole.OWNER,
                status=MembershipStatus.ACTIVE,
            ),
            TenantMembership(
                id=UUID("bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbb6"),
                tenant_id=other_tenant.id,
                user_id=other.id,
                role=MembershipRole.OWNER,
                status=MembershipStatus.ACTIVE,
            ),
        ]
    )
    await session.commit()


async def _request(
    client: TestClient,
    session: AsyncSession,
    *,
    path: str = "/api/v1/me/tenants",
    headers: dict[str, str] | None = None,
):
    app.dependency_overrides[get_request_uow] = lambda: _Uow(session)
    try:
        return client.get(path, headers=headers or {})
    finally:
        app.dependency_overrides.pop(get_request_uow, None)


@pytest.mark.asyncio
async def test_discovery_returns_only_active_memberships_and_tenants(
    authenticated_client: TestClient,
    sqlite_session: AsyncSession,
) -> None:
    await _seed(sqlite_session)

    response = await _request(
        authenticated_client,
        sqlite_session,
        headers={"X-Tenant-ID": "ignored-by-discovery"},
    )

    assert response.status_code == 200
    data = response.json()["data"]
    assert [item["tenant_slug"] for item in data["items"]] == ["alpha", "beta"]
    assert data["items"][0] == {
        "tenant_id": "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa1",
        "tenant_slug": "alpha",
        "tenant_name": "Alpha",
        "role": "owner",
    }
    assert data["items"][1]["role"] == "viewer"
    serialized = str(response.json())
    for forbidden in ("email", "oidc_issuer", "oidc_subject", "access_token", "refresh_token"):
        assert forbidden not in serialized


@pytest.mark.asyncio
async def test_discovery_does_not_enum_other_users_or_need_tenant_header(
    authenticated_client: TestClient,
    sqlite_session: AsyncSession,
) -> None:
    await _seed(sqlite_session)

    response = await _request(
        authenticated_client,
        sqlite_session,
        path="/api/v1/me/tenants?user_id=99999999-9999-9999-9999-999999999999",
    )

    assert response.status_code == 200
    assert [item["tenant_slug"] for item in response.json()["data"]["items"]] == [
        "alpha",
        "beta",
    ]


@pytest.mark.asyncio
async def test_discovery_returns_empty_list_without_membership(
    authenticated_client: TestClient,
    sqlite_session: AsyncSession,
) -> None:
    await _seed(sqlite_session)

    # Remove both active memberships for the principal, leaving only denied fixtures.
    from sqlalchemy import delete

    await sqlite_session.execute(
        delete(TenantMembership).where(
            TenantMembership.user_id == PRINCIPAL_ID,
            TenantMembership.status == MembershipStatus.ACTIVE,
        )
    )
    await sqlite_session.commit()

    response = await _request(authenticated_client, sqlite_session)

    assert response.status_code == 200
    assert response.json()["data"] == {"items": []}


def test_discovery_requires_authentication(client: TestClient) -> None:
    response = client.get("/api/v1/me/tenants")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "authentication_required"


def test_openapi_contains_tenant_discovery() -> None:
    paths = app.openapi()["paths"]
    assert "/api/v1/me/tenants" in paths
    assert "get" in paths["/api/v1/me/tenants"]
