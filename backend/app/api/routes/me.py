from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Request

from app.core.responses import response_meta
from app.core.security import AuthenticatedPrincipal, require_authenticated_principal
from app.schemas.common import ApiEnvelope
from app.schemas.me import MeData

router = APIRouter(prefix="/me", tags=["identity"])

PrincipalDependency = Annotated[
    AuthenticatedPrincipal,
    Depends(require_authenticated_principal),
]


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
