from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Path, Query, Request

from app.api.deps import require_permission
from app.api.pagination import decode_run_cursor, encode_run_cursor
from app.core.errors import AppError
from app.core.rbac import Permission
from app.core.responses import response_meta
from app.core.tenancy import TenantContext
from app.core.uow import RequestUnitOfWork, get_request_uow
from app.domain.models import ExecutionStatus
from app.repositories.execution_run_repository import ExecutionRunRepository
from app.schemas.common import ApiEnvelope, ErrorEnvelope
from app.schemas.execution_runs import ExecutionRunListData, ExecutionRunResponse

router = APIRouter(prefix="/runs", tags=["execution"])

RUN_ERROR_RESPONSES = {
    400: {"model": ErrorEnvelope, "description": "Invalid run cursor."},
    401: {"model": ErrorEnvelope, "description": "Authentication required."},
    403: {"model": ErrorEnvelope, "description": "Tenant or RBAC permission denied."},
    404: {"model": ErrorEnvelope, "description": "Run not found in this tenant."},
    422: {"model": ErrorEnvelope, "description": "Invalid run query."},
    500: {"model": ErrorEnvelope, "description": "Unexpected execution query failure."},
}

UowDependency = Annotated[RequestUnitOfWork, Depends(get_request_uow)]


@router.get(
    "",
    response_model=ApiEnvelope[ExecutionRunListData],
    responses=RUN_ERROR_RESPONSES,
    summary="List tenant execution runs",
    description=(
        "Returns execution runs for the current tenant. Optional Agent and status "
        "filters are applied before keyset pagination."
    ),
    openapi_extra={"x-required-permission": "agent:read"},
)
async def list_runs(
    request: Request,
    uow: UowDependency,
    context: Annotated[TenantContext, Depends(require_permission(Permission.AGENT_READ))],
    agent_id: Annotated[UUID | None, Query()] = None,
    status: Annotated[ExecutionStatus | None, Query()] = None,
    page_size: Annotated[int, Query(ge=1, le=100)] = 50,
    cursor: Annotated[str | None, Query(max_length=512)] = None,
) -> ApiEnvelope[ExecutionRunListData]:
    items, next_cursor, has_more = await ExecutionRunRepository(
        uow.session,
        context.tenant_id,
    ).list_page(
        agent_id=agent_id,
        status=status,
        limit=page_size,
        cursor=decode_run_cursor(cursor),
    )
    return ApiEnvelope[ExecutionRunListData](
        data=ExecutionRunListData(
            items=[ExecutionRunResponse.from_run(run) for run in items],
            next_cursor=encode_run_cursor(next_cursor) if next_cursor else None,
            has_more=has_more,
        ),
        meta=response_meta(request),
    )


@router.get(
    "/{run_id}",
    response_model=ApiEnvelope[ExecutionRunResponse],
    responses=RUN_ERROR_RESPONSES,
    summary="Get a tenant execution run",
    description=(
        "Returns one Run only when it belongs to the current tenant. Foreign or "
        "nonexistent runs share the same 404 response."
    ),
    openapi_extra={"x-required-permission": "agent:read"},
)
async def get_run(
    request: Request,
    uow: UowDependency,
    context: Annotated[TenantContext, Depends(require_permission(Permission.AGENT_READ))],
    run_id: Annotated[UUID, Path()],
) -> ApiEnvelope[ExecutionRunResponse]:
    run = await ExecutionRunRepository(
        uow.session,
        context.tenant_id,
    ).get_by_id(run_id)
    if run is None:
        raise AppError(
            status_code=404,
            code="run_not_found",
            message="The requested execution run was not found.",
        )
    return ApiEnvelope[ExecutionRunResponse](
        data=ExecutionRunResponse.from_run(run),
        meta=response_meta(request),
    )
