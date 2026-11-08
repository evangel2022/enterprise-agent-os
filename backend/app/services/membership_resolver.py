from __future__ import annotations

import logging
from uuid import UUID

from sqlalchemy import select

from app.core.errors import AppError
from app.core.security import AuthenticatedPrincipal
from app.core.tenancy import TenantContext
from app.core.uow import RequestUnitOfWork
from app.domain.models import (
    MembershipRole,
    MembershipStatus,
    Tenant,
    TenantMembership,
    TenantStatus,
)

logger = logging.getLogger(__name__)

_ALLOWED_ROLES = frozenset(
    {
        MembershipRole.OWNER,
        MembershipRole.ADMIN,
        MembershipRole.OPERATOR,
        MembershipRole.AUDITOR,
        MembershipRole.VIEWER,
    }
)


class MembershipResolver:
    """Resolve a server-authoritative tenant context from the local membership.

    The membership query runs under the user-scoped RLS policy with
    ``eaos.user_id`` already set. It deliberately does not set or require
    ``eaos.tenant_id``: tenant discovery must work before the selected tenant is
    trusted. The tenant query still runs under its membership-bound RLS policy.
    """

    async def resolve(
        self,
        *,
        uow: RequestUnitOfWork,
        principal: AuthenticatedPrincipal,
        tenant_id: UUID,
    ) -> TenantContext:
        membership_result = await uow.session.execute(
            select(
                TenantMembership.id,
                TenantMembership.user_id,
                TenantMembership.tenant_id,
                TenantMembership.role,
                TenantMembership.status,
            )
            .where(
                TenantMembership.user_id == principal.user_id,
                TenantMembership.tenant_id == tenant_id,
            )
            .limit(2)
        )
        memberships = membership_result.all()
        if not memberships:
            raise AppError(
                status_code=403,
                code="tenant_access_denied",
                message="The current user is not authorized for this tenant.",
            )
        if len(memberships) != 1:
            logger.error(
                "Membership integrity violation",
                extra={"event": "membership_integrity_violation"},
            )
            raise AppError(
                status_code=403,
                code="tenant_access_denied",
                message="The current user is not authorized for this tenant.",
            )

        membership = memberships[0]
        try:
            role = MembershipRole(membership.role)
        except ValueError as exc:
            logger.error(
                "Unknown membership role",
                extra={"event": "membership_role_invalid"},
            )
            raise AppError(
                status_code=403,
                code="tenant_access_denied",
                message="The current user is not authorized for this tenant.",
            ) from exc

        if membership.status is not MembershipStatus.ACTIVE or role not in _ALLOWED_ROLES:
            raise AppError(
                status_code=403,
                code="tenant_access_denied",
                message="The current user is not authorized for this tenant.",
            )

        tenant_result = await uow.session.execute(
            select(Tenant.id, Tenant.status).where(Tenant.id == tenant_id).limit(2)
        )
        tenants = tenant_result.all()
        if not tenants or len(tenants) != 1:
            raise AppError(
                status_code=403,
                code="tenant_access_denied",
                message="The current user is not authorized for this tenant.",
            )
        tenant = tenants[0]
        if tenant.status is not TenantStatus.ACTIVE:
            raise AppError(
                status_code=403,
                code="tenant_access_denied",
                message="The current user is not authorized for this tenant.",
            )

        return TenantContext(
            user_id=principal.user_id,
            tenant_id=tenant.id,
            membership_id=membership.id,
            role=role,
        )
