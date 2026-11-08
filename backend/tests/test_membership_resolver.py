from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Annotated

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_tenant_context
from app.core.errors import AppError, register_exception_handlers
from app.core.security import AuthenticatedPrincipal, require_authenticated_principal
from app.core.tenancy import TenantContext
from app.core.uow import get_request_uow
from app.domain.models import (
    MembershipRole,
    MembershipStatus,
    Tenant,
    TenantMembership,
    TenantStatus,
    User,
)
from app.services.membership_resolver import MembershipResolver

ISSUER = "https://stage4.invalid"


class FakeUow:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def set_user_id(self, user_id: uuid.UUID) -> None:
        return None

    async def set_tenant_id(self, tenant_id: uuid.UUID) -> None:
        return None


async def _fixtures(
    session: AsyncSession,
    *,
    membership_status: MembershipStatus = MembershipStatus.ACTIVE,
    tenant_status: TenantStatus = TenantStatus.ACTIVE,
) -> tuple[Tenant, User, TenantMembership]:
    tenant = Tenant(
        id=uuid.uuid4(),
        slug=f"tenant-{uuid.uuid4().hex[:8]}",
        name="Stage4 Tenant",
        status=tenant_status,
    )
    user = User(
        id=uuid.uuid4(),
        email=f"user-{uuid.uuid4().hex[:8]}@example.invalid",
        display_name="Stage4 User",
        is_active=True,
        oidc_issuer=ISSUER,
        oidc_subject=f"subject-{uuid.uuid4()}",
    )
    session.add_all([tenant, user])
    await session.flush()
    membership = TenantMembership(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        user_id=user.id,
        role=MembershipRole.OWNER,
        status=membership_status,
        revoked_at=None,
    )
    if membership_status is MembershipStatus.REVOKED:
        membership.revoked_at = datetime.now(UTC)
    session.add(membership)
    await session.commit()
    return tenant, user, membership


async def test_resolver_returns_server_context(sqlite_session: AsyncSession) -> None:
    tenant, user, membership = await _fixtures(sqlite_session)
    principal = AuthenticatedPrincipal(user_id=user.id, is_active=True)

    context = await MembershipResolver().resolve(
        uow=FakeUow(sqlite_session),
        principal=principal,
        tenant_id=tenant.id,
    )

    assert context.user_id == user.id
    assert context.tenant_id == tenant.id
    assert context.membership_id == membership.id
    assert context.role is MembershipRole.OWNER


async def test_resolver_denies_missing_membership(sqlite_session: AsyncSession) -> None:
    tenant, user, _ = await _fixtures(sqlite_session)
    other_tenant = Tenant(
        id=uuid.uuid4(),
        slug=f"other-{uuid.uuid4().hex[:8]}",
        name="Other Tenant",
    )
    sqlite_session.add(other_tenant)
    await sqlite_session.commit()

    with pytest.raises(AppError) as exc_info:
        await MembershipResolver().resolve(
            uow=FakeUow(sqlite_session),
            principal=AuthenticatedPrincipal(user_id=user.id, is_active=True),
            tenant_id=other_tenant.id,
        )

    assert exc_info.value.status_code == 403
    assert exc_info.value.code == "tenant_access_denied"


@pytest.mark.parametrize(
    "membership_status",
    [MembershipStatus.SUSPENDED, MembershipStatus.REVOKED],
)
async def test_resolver_denies_inactive_membership(
    sqlite_session: AsyncSession,
    membership_status: MembershipStatus,
) -> None:
    tenant, user, _ = await _fixtures(
        sqlite_session,
        membership_status=membership_status,
    )

    with pytest.raises(AppError) as exc_info:
        await MembershipResolver().resolve(
            uow=FakeUow(sqlite_session),
            principal=AuthenticatedPrincipal(user_id=user.id, is_active=True),
            tenant_id=tenant.id,
        )

    assert exc_info.value.status_code == 403
    assert exc_info.value.code == "tenant_access_denied"


async def test_resolver_denies_suspended_tenant(sqlite_session: AsyncSession) -> None:
    tenant, user, _ = await _fixtures(
        sqlite_session,
        tenant_status=TenantStatus.SUSPENDED,
    )

    with pytest.raises(AppError) as exc_info:
        await MembershipResolver().resolve(
            uow=FakeUow(sqlite_session),
            principal=AuthenticatedPrincipal(user_id=user.id, is_active=True),
            tenant_id=tenant.id,
        )

    assert exc_info.value.status_code == 403
    assert exc_info.value.code == "tenant_access_denied"


async def test_resolver_does_not_trust_another_user_id(sqlite_session: AsyncSession) -> None:
    tenant, _, _ = await _fixtures(sqlite_session)
    other_user = User(
        id=uuid.uuid4(),
        email=f"other-{uuid.uuid4().hex[:8]}@example.invalid",
        display_name="Other",
        is_active=True,
        oidc_issuer=ISSUER,
        oidc_subject=f"other-{uuid.uuid4()}",
    )
    sqlite_session.add(other_user)
    await sqlite_session.commit()

    with pytest.raises(AppError) as exc_info:
        await MembershipResolver().resolve(
            uow=FakeUow(sqlite_session),
            principal=AuthenticatedPrincipal(user_id=other_user.id, is_active=True),
            tenant_id=tenant.id,
        )

    assert exc_info.value.status_code == 403
    assert exc_info.value.code == "tenant_access_denied"


def _tenant_test_app() -> FastAPI:
    test_app = FastAPI()
    register_exception_handlers(test_app)

    @test_app.get("/tenant")
    async def tenant_endpoint(
        context: Annotated[TenantContext, Depends(get_tenant_context)],
    ) -> dict[str, str]:
        return {
            "user_id": str(context.user_id),
            "tenant_id": str(context.tenant_id),
            "membership_id": str(context.membership_id),
            "role": context.role.value,
        }

    return test_app


async def test_tenant_dependency_returns_400_for_missing_header(
    sqlite_session: AsyncSession,
) -> None:
    _, user, _ = await _fixtures(sqlite_session)
    test_app = _tenant_test_app()
    test_app.dependency_overrides[require_authenticated_principal] = lambda: (
        AuthenticatedPrincipal(user_id=user.id, is_active=True)
    )
    test_app.dependency_overrides[get_request_uow] = lambda: FakeUow(sqlite_session)

    with TestClient(test_app) as client:
        response = client.get("/tenant")

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "tenant_selection_required"


async def test_tenant_dependency_returns_400_for_malformed_header(
    sqlite_session: AsyncSession,
) -> None:
    _, user, _ = await _fixtures(sqlite_session)
    test_app = _tenant_test_app()
    test_app.dependency_overrides[require_authenticated_principal] = lambda: (
        AuthenticatedPrincipal(user_id=user.id, is_active=True)
    )
    test_app.dependency_overrides[get_request_uow] = lambda: FakeUow(sqlite_session)

    with TestClient(test_app) as client:
        response = client.get("/tenant", headers={"X-Tenant-ID": "not-a-uuid"})

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "invalid_tenant_selection"


async def test_tenant_dependency_returns_403_for_no_membership(
    sqlite_session: AsyncSession,
) -> None:
    _, user, _ = await _fixtures(sqlite_session)
    other_tenant = Tenant(
        id=uuid.uuid4(),
        slug=f"other-{uuid.uuid4().hex[:8]}",
        name="Other Tenant",
    )
    sqlite_session.add(other_tenant)
    await sqlite_session.commit()
    test_app = _tenant_test_app()
    test_app.dependency_overrides[require_authenticated_principal] = lambda: (
        AuthenticatedPrincipal(user_id=user.id, is_active=True)
    )
    test_app.dependency_overrides[get_request_uow] = lambda: FakeUow(sqlite_session)

    with TestClient(test_app) as client:
        response = client.get(
            "/tenant",
            headers={"X-Tenant-ID": str(other_tenant.id)},
        )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "tenant_access_denied"


async def test_tenant_dependency_constructs_server_context(
    sqlite_session: AsyncSession,
) -> None:
    tenant, user, membership = await _fixtures(sqlite_session)
    test_app = _tenant_test_app()
    test_app.dependency_overrides[require_authenticated_principal] = lambda: (
        AuthenticatedPrincipal(user_id=user.id, is_active=True)
    )
    test_app.dependency_overrides[get_request_uow] = lambda: FakeUow(sqlite_session)

    with TestClient(test_app) as client:
        response = client.get(
            "/tenant",
            headers={"X-Tenant-ID": str(tenant.id)},
        )

    assert response.status_code == 200
    assert response.json() == {
        "user_id": str(user.id),
        "tenant_id": str(tenant.id),
        "membership_id": str(membership.id),
        "role": "owner",
    }
