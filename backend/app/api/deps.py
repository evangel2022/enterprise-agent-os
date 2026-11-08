from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Annotated, cast

from fastapi import Depends, Request

from app.core.errors import AppError
from app.core.rbac import AuthorizationService
from app.core.security import AuthenticatedPrincipal, require_authenticated_principal
from app.core.tenancy import TenantContext, parse_tenant_selection
from app.core.uow import RequestUnitOfWork, get_request_uow
from app.services.health import HealthService
from app.services.membership_resolver import MembershipResolver


def get_health_service(request: Request) -> HealthService:
    return cast(HealthService, request.app.state.health_service)


async def get_tenant_context(
    request: Request,
    principal: Annotated[AuthenticatedPrincipal, Depends(require_authenticated_principal)],
    uow: Annotated[RequestUnitOfWork, Depends(get_request_uow)],
) -> TenantContext:
    """Resolve the tenant after authentication and before tenant-scoped work.

    The tenant GUC is set only after the resolver returns a verified active
    membership and active tenant. Membership lookup itself uses only user GUC.
    Duplicate selectors are rejected rather than choosing one arbitrarily.
    """

    selector_values = request.headers.getlist("x-tenant-id")
    if len(selector_values) > 1:
        raise AppError(
            status_code=400,
            code="invalid_tenant_selection",
            message="X-Tenant-ID must be supplied at most once.",
        )
    tenant_id = parse_tenant_selection(selector_values[0] if selector_values else None)
    context = await MembershipResolver().resolve(
        uow=uow,
        principal=principal,
        tenant_id=tenant_id,
    )
    await uow.set_tenant_id(context.tenant_id)
    return context


def require_permission(
    permission: object,
) -> Callable[..., Awaitable[TenantContext]]:
    """Build a default-deny RBAC dependency for one tenant-scoped operation.

    The dependency first resolves the authenticated TenantContext, then checks
    the server-owned membership role. Unknown permission values are denied at
    request time rather than granting access. There is no bypass switch.
    """

    async def permission_dependency(
        context: Annotated[TenantContext, Depends(get_tenant_context)],
    ) -> TenantContext:
        AuthorizationService.authorize(context, permission)
        return context

    return permission_dependency
