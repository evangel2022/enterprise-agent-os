from __future__ import annotations

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.models import MembershipRole, TenantMembership
from app.repositories.sqlalchemy_repositories import (
    SqlAlchemyMembershipRepository,
    SqlAlchemyTenantRepository,
    SqlAlchemyUserRepository,
)


class TenantAccessDeniedError(Exception):
    """Raised when a principal has no membership in the requested tenant."""


class TenancyService:
    """Phase 1-A tenancy repository orchestration.

    This service is intentionally not exposed by an HTTP route. Without an
    authenticated principal, accepting a caller-supplied tenant or user ID would
    create a development authentication backdoor.
    """

    def __init__(self, session: AsyncSession) -> None:
        self._tenants = SqlAlchemyTenantRepository(session)
        self._users = SqlAlchemyUserRepository(session)
        self._memberships = SqlAlchemyMembershipRepository(session)
        self._session = session

    async def add_member(
        self, *, tenant_id: UUID, user_id: UUID, role: MembershipRole
    ) -> TenantMembership:
        tenant = await self._tenants.get_by_id(tenant_id)
        if tenant is None:
            raise LookupError("Tenant does not exist")
        user = await self._users.get_by_id(user_id)
        if user is None:
            raise LookupError("User does not exist")

        existing = await self._memberships.get_for_user_and_tenant(
            user_id=user_id, tenant_id=tenant_id
        )
        if existing is not None:
            raise ValueError("User is already a member of this tenant")

        membership = TenantMembership(tenant_id=tenant_id, user_id=user_id, role=role)
        await self._memberships.add(membership)
        await self._session.commit()
        await self._session.refresh(membership)
        return membership

    async def require_membership(self, *, tenant_id: UUID, user_id: UUID) -> TenantMembership:
        membership = await self._memberships.get_for_user_and_tenant(
            user_id=user_id, tenant_id=tenant_id
        )
        if membership is None:
            raise TenantAccessDeniedError("Membership is required for this tenant")
        return membership
