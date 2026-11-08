from __future__ import annotations

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.models import (
    MembershipRole,
    MembershipStatus,
    Tenant,
    TenantMembership,
    TenantStatus,
)
from app.schemas.me import TenantMembershipSummary


class TenantDiscoveryService:
    """Read active memberships for the authenticated user.

    This service deliberately does not set or require eaos.tenant_id. The
    request UoW has already set transaction-local eaos.user_id; existing
    membership/tenant RLS and column grants provide the isolation boundary.
    """

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_active_for_user(self, user_id: UUID) -> list[TenantMembershipSummary]:
        statement = (
            select(
                TenantMembership.tenant_id,
                Tenant.slug,
                Tenant.name,
                TenantMembership.role,
            )
            .join(
                Tenant,
                Tenant.id == TenantMembership.tenant_id,
            )
            .where(
                TenantMembership.user_id == user_id,
                TenantMembership.status == MembershipStatus.ACTIVE,
                Tenant.status == TenantStatus.ACTIVE,
            )
            .order_by(
                func.lower(Tenant.name),
                Tenant.slug,
                Tenant.id,
            )
        )
        result = await self._session.execute(statement)
        return [
            TenantMembershipSummary(
                tenant_id=row.tenant_id,
                tenant_slug=row.slug,
                tenant_name=row.name,
                role=MembershipRole(row.role),
            )
            for row in result.all()
        ]
