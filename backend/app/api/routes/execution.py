from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Path, Query, Request, Response

from app.api.deps import require_permission
from app.api.pagination import decode_run_cursor, encode_run_cursor
from app.core.errors import AppError
from app.core.rbac import Permission
from app.core.responses import get_request_id, response_meta
from app.core.tenancy import TenantContext
from app.core.uow import RequestUnitOfWork, get_request_uow
from app.repositories.execution_run_repository import ExecutionRunRepository
from app.schemas.common import ApiEnvelope, ErrorEnvelope
from app.schemas.execution_runs import (
    ExecutionRunListData,
    ExecutionRunRequest,
    ExecutionRunResponse,
)
from app.services.agent_service import AgentService
from app.services.execution_service import (
    AgentNotActiveError,
    DispatchRejectedError,
    ExecutionService,
    IdempotencyConflictError,
    InvalidTransitionError,
)

router = APIRouter(prefix="/agents", tags=["execution"])

EXECUTION_ERROR_RESPONSES = {
    400: {"model": ErrorEnvelope, "description": "Invalid execution cursor or input."},
    401: {"model": ErrorEnvelope, "description": "Authentication required."},
    403: {"model": ErrorEnvelope, "description": "Tenant or RBAC permission denied."},
    404: {"model": ErrorEnvelope, "description": "Agent not found in this tenant."},
    409: {"model": ErrorEnvelope, "description": "Agent is not active."},
    422: {"model": ErrorEnvelope, "description": "Invalid execution input."},
    500: {"model": ErrorEnvelope, "description": "Unexpected execution failure."},
}

UowDependency = Annotated[RequestUnitOfWork, Depends(get_request_uow)]


def _agent_service(
    request: Request,
    uow: RequestUnitOfWork,
    context: TenantContext,
) -> AgentService:
    return AgentService(uow.session, context, get_request_id(request))


@router.post(
    "/{agent_id}/execute",
    response_model=ApiEnvelope[ExecutionRunResponse],
    responses=EXECUTION_ERROR_RESPONSES,
    summary="Execute an active Agent with deterministic runtime",
    description=(
        "Validates the authenticated tenant membership and agent:execute permission, "
        "requires an active Agent, persists a run, and executes the deterministic runtime."
    ),
    openapi_extra={"x-required-permission": "agent:execute"},
)
async def execute_agent(
    request: Request,
    response: Response,
    uow: UowDependency,
    context: Annotated[TenantContext, Depends(require_permission(Permission.AGENT_EXECUTE))],
    agent_id: Annotated[UUID, Path()],
    payload: ExecutionRunRequest,
    idempotency_key: Annotated[
        str | None,
        Header(alias="Idempotency-Key", max_length=128),
    ] = None,
) -> ApiEnvelope[ExecutionRunResponse]:
    key = idempotency_key.strip() if idempotency_key is not None else None
    if key == "":
        raise AppError(
            status_code=400,
            code="invalid_idempotency_key",
            message="Idempotency-Key must not be empty.",
        )

    agent = await _agent_service(request, uow, context).get_agent(agent_id)
    service = ExecutionService(
        request.app.state.session_factory,
        context,
        get_request_id(request),
        settings=request.app.state.settings,
    )
    try:
        run = await service.execute(
            agent=agent,
            input_payload=payload.input,
            idempotency_key=key,
        )
    except AgentNotActiveError as exc:
        raise AppError(
            status_code=409,
            code="agent_not_active",
            message=str(exc),
        ) from exc
    except IdempotencyConflictError as exc:
        raise AppError(
            status_code=409,
            code="idempotency_key_conflict",
            message=str(exc),
        ) from exc
    except DispatchRejectedError as exc:
        raise AppError(
            status_code=409,
            code="execution_not_dispatchable",
            message=str(exc),
        ) from exc
    except InvalidTransitionError as exc:
        raise AppError(
            status_code=409,
            code="execution_state_conflict",
            message=str(exc),
        ) from exc
    response.status_code = 200
    return ApiEnvelope[ExecutionRunResponse](
        data=ExecutionRunResponse.from_run(run),
        meta=response_meta(request),
    )


@router.get(
    "/{agent_id}/runs",
    response_model=ApiEnvelope[ExecutionRunListData],
    responses=EXECUTION_ERROR_RESPONSES,
    summary="List execution runs for an Agent",
    description="Returns persisted tenant-scoped runs using agent:read.",
    openapi_extra={"x-required-permission": "agent:read"},
)
async def list_agent_runs(
    request: Request,
    uow: UowDependency,
    context: Annotated[TenantContext, Depends(require_permission(Permission.AGENT_READ))],
    agent_id: Annotated[UUID, Path()],
    page_size: Annotated[int, Query(ge=1, le=100)] = 50,
    cursor: Annotated[str | None, Query(max_length=512)] = None,
) -> ApiEnvelope[ExecutionRunListData]:
    # Resolve the Agent through the same tenant-scoped service before querying runs.
    await _agent_service(request, uow, context).get_agent(agent_id)
    items, next_cursor, has_more = await ExecutionRunRepository(
        uow.session,
        context.tenant_id,
    ).list_page(
        agent_id=agent_id,
        limit=page_size,
        cursor=decode_run_cursor(cursor),
    )
    data = ExecutionRunListData(
        items=[ExecutionRunResponse.from_run(run) for run in items],
        next_cursor=encode_run_cursor(next_cursor) if next_cursor else None,
        has_more=has_more,
    )
    return ApiEnvelope[ExecutionRunListData](data=data, meta=response_meta(request))
