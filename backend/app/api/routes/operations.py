from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Request

from app.api.deps import require_permission
from app.core.rbac import Permission
from app.core.responses import response_meta
from app.core.tenancy import TenantContext
from app.core.uow import RequestUnitOfWork, get_request_uow
from app.schemas.common import ApiEnvelope, ErrorEnvelope
from app.schemas.operations import OperationsSummaryResponse
from app.services.operations_service import OperationsSummaryService

router = APIRouter(prefix="/operations", tags=["operations"])

OPERATIONS_ERROR_RESPONSES = {
    401: {"model": ErrorEnvelope, "description": "Authentication required."},
    403: {"model": ErrorEnvelope, "description": "Tenant or RBAC permission denied."},
    422: {"model": ErrorEnvelope, "description": "Invalid summary query."},
    500: {"model": ErrorEnvelope, "description": "Unexpected summary failure."},
}

UowDependency = Annotated[RequestUnitOfWork, Depends(get_request_uow)]


@router.get(
    "/summary",
    response_model=ApiEnvelope[OperationsSummaryResponse],
    responses=OPERATIONS_ERROR_RESPONSES,
    summary="Get tenant operations summary",
    description=(
        "Returns database-computed current Agent counts and windowed ExecutionRun "
        "aggregates for the authenticated tenant."
    ),
    openapi_extra={"x-required-permission": "agent:read"},
)
async def get_operations_summary(
    request: Request,
    uow: UowDependency,
    context: Annotated[TenantContext, Depends(require_permission(Permission.AGENT_READ))],
    window: Annotated[Literal["7d", "30d"], Query()] = "7d",
) -> ApiEnvelope[OperationsSummaryResponse]:
    service = OperationsSummaryService(uow.session, context)
    data = await service.summary(window)
    return ApiEnvelope[OperationsSummaryResponse](
        data=OperationsSummaryResponse.model_validate(data),
        meta=response_meta(request),
    )
