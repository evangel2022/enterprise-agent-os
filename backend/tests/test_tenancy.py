from __future__ import annotations

import uuid

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.core.tenancy import parse_tenant_selection
from app.domain.models import (
    Base,
    MembershipRole,
    Tenant,
    TenantMembership,
    User,
)
from app.repositories.sqlalchemy_repositories import (
    SqlAlchemyMembershipRepository,
    SqlAlchemyTenantRepository,
    SqlAlchemyUserRepository,
)
from app.services.tenancy import TenancyService, TenantAccessDeniedError


def test_metadata_contains_only_phase_1a_tenancy_tables() -> None:
    assert set(Base.metadata.tables) == {
        "tenants",
        "users",
        "tenant_memberships",
        "agents",
        "agent_events",
        "execution_runs",
    }


async def _create_tenant_and_user(session: AsyncSession) -> tuple[Tenant, User]:
    tenant = await SqlAlchemyTenantRepository(session).add(
        Tenant(slug="acme", name="Acme Private Cloud")
    )
    user = await SqlAlchemyUserRepository(session).add(
        User(email="Analyst@Acme.Example", display_name="Avery Analyst")
    )
    await session.commit()
    await session.refresh(tenant)
    await session.refresh(user)
    return tenant, user


async def test_repository_persists_and_reads_tenant_user_and_membership(
    sqlite_session: AsyncSession,
) -> None:
    tenant, user = await _create_tenant_and_user(sqlite_session)
    memberships = SqlAlchemyMembershipRepository(sqlite_session)

    membership = await memberships.add(
        TenantMembership(tenant_id=tenant.id, user_id=user.id, role=MembershipRole.OWNER)
    )
    await sqlite_session.commit()
    await sqlite_session.refresh(membership)

    found = await memberships.get_for_user_and_tenant(user_id=user.id, tenant_id=tenant.id)
    assert found is not None
    assert found.role is MembershipRole.OWNER
    assert membership.created_at is not None
    assert membership.updated_at is not None

    users = SqlAlchemyUserRepository(sqlite_session)
    normalized = await users.get_by_email("  ANALYST@acme.example  ")
    assert normalized is not None
    assert normalized.display_name == "Avery Analyst"

    tenants = SqlAlchemyTenantRepository(sqlite_session)
    assert await tenants.get_by_slug("acme") is not None


async def test_membership_is_unique_per_tenant_and_user(sqlite_session: AsyncSession) -> None:
    tenant, user = await _create_tenant_and_user(sqlite_session)
    memberships = SqlAlchemyMembershipRepository(sqlite_session)
    await memberships.add(
        TenantMembership(tenant_id=tenant.id, user_id=user.id, role=MembershipRole.OPERATOR)
    )
    await sqlite_session.commit()

    with pytest.raises(IntegrityError):
        await memberships.add(
            TenantMembership(tenant_id=tenant.id, user_id=user.id, role=MembershipRole.ADMIN)
        )


async def test_tenancy_service_enforces_membership(sqlite_session: AsyncSession) -> None:
    tenant, user = await _create_tenant_and_user(sqlite_session)
    service = TenancyService(sqlite_session)

    with pytest.raises(TenantAccessDeniedError):
        await service.require_membership(tenant_id=tenant.id, user_id=user.id)

    await service.add_member(tenant_id=tenant.id, user_id=user.id, role=MembershipRole.ADMIN)
    membership = await service.require_membership(tenant_id=tenant.id, user_id=user.id)

    assert membership.role is MembershipRole.ADMIN
    assert membership.tenant_id == tenant.id


async def test_tenant_selection_requires_a_valid_uuid() -> None:
    tenant_id = uuid.uuid4()

    assert parse_tenant_selection(str(tenant_id)) == tenant_id

    with pytest.raises(AppError) as missing:
        parse_tenant_selection(None)
    assert missing.value.status_code == 400
    assert missing.value.code == "tenant_selection_required"

    with pytest.raises(AppError) as invalid:
        parse_tenant_selection("not-a-uuid")
    assert invalid.value.code == "invalid_tenant_selection"
