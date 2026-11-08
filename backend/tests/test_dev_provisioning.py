from __future__ import annotations

from datetime import UTC, datetime

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.models import (
    MembershipRole,
    MembershipStatus,
    Tenant,
    TenantMembership,
    User,
)
from app.repositories.sqlalchemy_repositories import (
    SqlAlchemyMembershipRepository,
    SqlAlchemyTenantRepository,
    SqlAlchemyUserRepository,
)
from app.services.dev_provisioning import DevProvisioningError, DevProvisioningService
from app.services.tenancy import TenancyService

ISSUER = "http://localhost:8180/realms/enterprise-agent-os-test"
SUBJECT = "keycloak-subject-test-owner"


def _service(session: AsyncSession, *, environment: str = "test", confirmed: bool = True):
    return DevProvisioningService(
        session,
        environment=environment,
        expected_issuer=ISSUER,
        confirmed=confirmed,
    )


async def _provision(
    session: AsyncSession,
    *,
    subject: str = SUBJECT,
    email: str = "test-owner@example.invalid",
    tenant_slug: str = "dev-agent-tenant",
    role: str = "owner",
):
    return await _service(session).provision(
        issuer=ISSUER,
        subject=subject,
        email=email,
        display_name="Local Agent Registry Developer",
        tenant_slug=tenant_slug,
        tenant_name="Local Agent Registry Tenant",
        role=role,
    )


@pytest.mark.asyncio
async def test_first_provisioning_creates_user_tenant_and_active_membership(
    sqlite_session: AsyncSession,
) -> None:
    result = await _provision(sqlite_session)

    assert result.user_reused is False
    assert result.tenant_reused is False
    assert result.membership_reused is False
    assert result.role is MembershipRole.OWNER

    user = await sqlite_session.get(User, result.user_id)
    tenant = await sqlite_session.get(Tenant, result.tenant_id)
    membership = await sqlite_session.get(TenantMembership, result.membership_id)
    assert user is not None
    assert user.oidc_issuer == ISSUER
    assert user.oidc_subject == SUBJECT
    assert user.is_active is True
    assert tenant is not None
    assert tenant.slug == "dev-agent-tenant"
    assert membership is not None
    assert membership.status is MembershipStatus.ACTIVE


@pytest.mark.asyncio
async def test_repeated_provisioning_is_idempotent(sqlite_session: AsyncSession) -> None:
    first = await _provision(sqlite_session)
    second = await _provision(sqlite_session)

    assert second.user_reused is True
    assert second.tenant_reused is True
    assert second.membership_reused is True
    assert second.user_id == first.user_id
    assert second.tenant_id == first.tenant_id
    assert second.membership_id == first.membership_id
    assert await sqlite_session.scalar(select(func.count()).select_from(User)) == 1
    assert await sqlite_session.scalar(select(func.count()).select_from(Tenant)) == 1
    assert await sqlite_session.scalar(select(func.count()).select_from(TenantMembership)) == 1


@pytest.mark.asyncio
async def test_existing_active_membership_is_reused_without_role_escalation(
    sqlite_session: AsyncSession,
) -> None:
    first = await _provision(sqlite_session, role="operator")
    second = await _provision(sqlite_session, role="owner")

    assert second.membership_reused is True
    assert second.membership_id == first.membership_id
    assert second.role is MembershipRole.OPERATOR


@pytest.mark.asyncio
async def test_revoked_membership_is_not_revived(sqlite_session: AsyncSession) -> None:
    users = SqlAlchemyUserRepository(sqlite_session)
    tenants = SqlAlchemyTenantRepository(sqlite_session)
    memberships = SqlAlchemyMembershipRepository(sqlite_session)

    user = await users.add(
        User(
            email="revoked@example.invalid",
            display_name="Revoked User",
            oidc_issuer=ISSUER,
            oidc_subject=SUBJECT,
        )
    )
    tenant = await tenants.add(Tenant(slug="revoked-tenant", name="Revoked Tenant"))
    membership = await memberships.add(
        TenantMembership(
            tenant_id=tenant.id,
            user_id=user.id,
            role=MembershipRole.OWNER,
            status=MembershipStatus.REVOKED,
            revoked_at=datetime.now(UTC),
        )
    )
    await sqlite_session.commit()
    membership_id = membership.id
    tenant_id = tenant.id

    with pytest.raises(DevProvisioningError, match="will not be revived"):
        await _service(sqlite_session).provision(
            issuer=ISSUER,
            subject=SUBJECT,
            email="revoked@example.invalid",
            display_name="Revoked User",
            tenant_slug="revoked-tenant",
            tenant_name="Revoked Tenant",
            role="owner",
        )

    refreshed = await sqlite_session.get(TenantMembership, membership_id)
    assert refreshed is not None
    assert refreshed.status is MembershipStatus.REVOKED
    assert (
        await sqlite_session.scalar(
            select(func.count())
            .select_from(TenantMembership)
            .where(TenantMembership.tenant_id == tenant_id)
        )
        == 1
    )


@pytest.mark.asyncio
async def test_email_collision_with_a_different_oidc_identity_fails_atomically(
    sqlite_session: AsyncSession,
) -> None:
    await SqlAlchemyUserRepository(sqlite_session).add(
        User(
            email="collision@example.invalid",
            display_name="Existing Local User",
            oidc_subject="different-subject",
            oidc_issuer=ISSUER,
        )
    )
    await sqlite_session.commit()

    with pytest.raises(DevProvisioningError, match="different local identity"):
        await _provision(
            sqlite_session,
            email="collision@example.invalid",
            tenant_slug="collision-tenant",
        )

    assert await sqlite_session.scalar(select(func.count()).select_from(User)) == 1
    assert await sqlite_session.scalar(select(func.count()).select_from(Tenant)) == 0
    assert await sqlite_session.scalar(select(func.count()).select_from(TenantMembership)) == 0


@pytest.mark.asyncio
async def test_provisioned_membership_can_be_required(sqlite_session: AsyncSession) -> None:
    result = await _provision(sqlite_session)

    membership = await TenancyService(sqlite_session).require_membership(
        tenant_id=result.tenant_id,
        user_id=result.user_id,
    )
    assert membership.id == result.membership_id
    assert membership.status is MembershipStatus.ACTIVE


def test_production_environment_is_rejected(sqlite_session: AsyncSession) -> None:
    with pytest.raises(DevProvisioningError, match="development or test"):
        DevProvisioningService(
            sqlite_session,
            environment="production",
            expected_issuer=ISSUER,
            confirmed=True,
        )


def test_confirmation_is_required(sqlite_session: AsyncSession) -> None:
    with pytest.raises(DevProvisioningError, match="confirmation"):
        DevProvisioningService(
            sqlite_session,
            environment="development",
            expected_issuer=ISSUER,
            confirmed=False,
        )
