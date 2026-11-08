from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Request

from app.core.responses import response_meta
from app.core.security import AuthenticatedPrincipal, require_authenticated_principal
from app.core.uow import RequestUnitOfWork, get_request_uow
from app.schemas.common import ApiEnvelope
from app.schemas.me import MeData, TenantDiscoveryData
from app.services.tenant_discovery import TenantDiscoveryService

router = APIRouter(prefix="/me", tags=["identity"])

PrincipalDependency = Annotated[
    AuthenticatedPrincipal,
    Depends(require_authenticated_principal),
]
UowDependency = Annotated[RequestUnitOfWork, Depends(get_request_uow)]


@router.get(
    "",
    response_model=ApiEnvelope[MeData],
    summary="Get the authenticated local principal",
    description=(
        "Returns only the minimal local profile for the verified principal. "
        "It never returns email, OIDC issuer/subject, raw claims, or tokens."
    ),
)
async def get_me(
    request: Request,
    principal: PrincipalDependency,
) -> ApiEnvelope[MeData]:
    return ApiEnvelope[MeData](
        data=MeData(id=principal.user_id, is_active=principal.is_active),
        meta=response_meta(request),
    )


@router.get(
    "/tenants",
    response_model=ApiEnvelope[TenantDiscoveryData],
    summary="List active tenant memberships for the current user",
    description=(
        "Returns only active memberships in active tenants. Requires authentication "
        "and does not require X-Tenant-ID. The query runs under the existing "
        "user-scoped RLS and the least-privileged runtime role."
    ),
)
async def get_my_tenants(
    request: Request,
    principal: PrincipalDependency,
    uow: UowDependency,
) -> ApiEnvelope[TenantDiscoveryData]:
    items = await TenantDiscoveryService(uow.session).list_active_for_user(principal.user_id)
    return ApiEnvelope[TenantDiscoveryData](
        data=TenantDiscoveryData(items=items),
        meta=response_meta(request),
    )
