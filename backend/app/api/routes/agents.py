from __future__ import annotations

from typing import Annotated, NoReturn
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Path, Query, Request, Response, status

from app.api.deps import require_permission
from app.api.etag import build_etag, parse_if_match
from app.api.pagination import (
    decode_agent_cursor,
    decode_event_cursor,
    encode_agent_cursor,
    encode_event_cursor,
)
from app.core.errors import AppError
from app.core.rbac import Permission
from app.core.responses import get_request_id, response_meta
from app.core.tenancy import TenantContext
from app.core.uow import RequestUnitOfWork, get_request_uow
from app.domain.exceptions import (
    AgentArchivedError,
    AgentDomainError,
    AgentDuplicateSlugError,
    AgentEmptyUpdateError,
    AgentExpectedRevisionRequiredError,
    AgentInvalidConfigurationError,
    AgentInvalidInputError,
    AgentInvalidLifecycleTransitionError,
    AgentInvalidRiskError,
    AgentInvalidTypeError,
    AgentNotFoundError,
    AgentPermissionDeniedError,
    AgentRevisionConflictError,
)
from app.domain.models import AgentRiskLevel, AgentStatus, AgentType
from app.schemas.agents import (
    AgentCreateRequest,
    AgentEventListData,
    AgentEventResponse,
    AgentListData,
    AgentResponse,
    AgentUpdateRequest,
    LifecycleRequest,
)
from app.schemas.common import ApiEnvelope, ErrorEnvelope
from app.services.agent_service import AgentService

AGENT_ERROR_RESPONSES = {
    400: {"model": ErrorEnvelope, "description": "Invalid cursor or If-Match."},
    401: {"model": ErrorEnvelope, "description": "Authentication required."},
    403: {"model": ErrorEnvelope, "description": "RBAC permission denied."},
    404: {"model": ErrorEnvelope, "description": "Agent not found in this tenant."},
    409: {"model": ErrorEnvelope, "description": "Lifecycle, archive, or slug conflict."},
    412: {"model": ErrorEnvelope, "description": "ETag revision conflict."},
    422: {"model": ErrorEnvelope, "description": "Validation or configuration error."},
    428: {"model": ErrorEnvelope, "description": "If-Match is required."},
    500: {"model": ErrorEnvelope, "description": "Unexpected internal error."},
}

router = APIRouter(
    prefix="/agents",
    tags=["agents"],
    responses=AGENT_ERROR_RESPONSES,
)
UowDependency = Annotated[RequestUnitOfWork, Depends(get_request_uow)]


def _service(
    request: Request,
    uow: RequestUnitOfWork,
    context: TenantContext,
) -> AgentService:
    return AgentService(uow.session, context, get_request_id(request))


def _agent_data(agent: object) -> AgentResponse:
    return AgentResponse.from_agent(agent)  # type: ignore[arg-type]


def _client_error(exc: AgentDomainError) -> AppError:
    if isinstance(exc, AgentNotFoundError):
        return AppError(404, "agent_not_found", "The requested Agent was not found.")
    if isinstance(exc, AgentPermissionDeniedError):
        return AppError(403, "agent_permission_denied", "The requested operation is not permitted.")
    if isinstance(exc, AgentDuplicateSlugError):
        return AppError(409, "agent_slug_conflict", "An Agent with this slug already exists.")
    if isinstance(exc, AgentInvalidLifecycleTransitionError):
        return AppError(
            409,
            "invalid_agent_lifecycle_transition",
            "The Agent lifecycle transition is not allowed.",
        )
    if isinstance(exc, AgentArchivedError):
        return AppError(409, "agent_archived", "Archived Agents cannot be modified this way.")
    if isinstance(exc, AgentExpectedRevisionRequiredError):
        return AppError(428, "if_match_required", "If-Match is required for this operation.")
    if isinstance(exc, AgentInvalidConfigurationError):
        return AppError(422, "invalid_agent_configuration", "Agent configuration is invalid.")
    if isinstance(exc, AgentInvalidTypeError):
        return AppError(422, "invalid_agent_type", "agent_type is invalid.")
    if isinstance(exc, AgentInvalidRiskError):
        return AppError(422, "invalid_agent_risk", "risk_level is invalid.")
    if isinstance(exc, AgentEmptyUpdateError):
        return AppError(422, "empty_agent_update", "At least one mutable field is required.")
    if isinstance(exc, AgentInvalidInputError):
        return AppError(422, "invalid_agent_input", "Agent input is invalid.")
    return AppError(422, "invalid_agent_input", "Agent operation is invalid.")


async def _raise_agent_error(
    exc: AgentDomainError,
    service: AgentService,
    agent_id: UUID | None,
) -> NoReturn:
    if isinstance(exc, AgentRevisionConflictError):
        current = None
        if agent_id is not None:
            try:
                current = await service.get_agent(agent_id)
            except AgentDomainError:
                current = None
        if current is None:
            raise AppError(
                412,
                "agent_revision_conflict",
                "The Agent revision does not match the supplied If-Match.",
            ) from exc
        etag = build_etag(current.revision)
        raise AppError(
            412,
            "agent_revision_conflict",
            "The Agent revision does not match the supplied If-Match.",
            details={"current_revision": current.revision, "etag": etag},
            headers={"ETag": etag},
        ) from exc
    raise _client_error(exc) from exc


@router.get(
    "",
    response_model=ApiEnvelope[AgentListData],
    summary="List tenant Agents",
    description="Lists persisted Agents in the verified tenant. Requires agent:read.",
    openapi_extra={"x-required-permission": "agent:read"},
)
async def list_agents(
    request: Request,
    uow: UowDependency,
    context: Annotated[TenantContext, Depends(require_permission(Permission.AGENT_READ))],
    page_size: Annotated[int, Query(ge=1, le=100)] = 50,
    cursor: Annotated[str | None, Query(max_length=512)] = None,
    status_filter: Annotated[AgentStatus | None, Query(alias="status")] = None,
    agent_type: Annotated[AgentType | None, Query()] = None,
    risk_level: Annotated[AgentRiskLevel | None, Query()] = None,
) -> ApiEnvelope[AgentListData]:
    service = _service(request, uow, context)
    try:
        page = await service.list_agents_page(
            page_size=page_size,
            cursor=decode_agent_cursor(cursor),
            status=status_filter,
            agent_type=agent_type,
            risk_level=risk_level,
        )
    except AgentDomainError as exc:
        await _raise_agent_error(exc, service, None)
    data = AgentListData(
        items=[_agent_data(agent) for agent in page.items],
        next_cursor=encode_agent_cursor(page.next_cursor) if page.next_cursor else None,
        has_more=page.has_more,
    )
    return ApiEnvelope[AgentListData](data=data, meta=response_meta(request))


@router.get(
    "/{agent_id}",
    response_model=ApiEnvelope[AgentResponse],
    summary="Get a tenant Agent",
    description="Returns one persisted Agent. Requires agent:read.",
    openapi_extra={"x-required-permission": "agent:read"},
)
async def get_agent(
    request: Request,
    response: Response,
    uow: UowDependency,
    context: Annotated[TenantContext, Depends(require_permission(Permission.AGENT_READ))],
    agent_id: Annotated[UUID, Path()],
) -> ApiEnvelope[AgentResponse]:
    service = _service(request, uow, context)
    try:
        agent = await service.get_agent(agent_id)
    except AgentDomainError as exc:
        await _raise_agent_error(exc, service, agent_id)
    data = _agent_data(agent)
    response.headers["ETag"] = build_etag(data.revision)
    return ApiEnvelope[AgentResponse](data=data, meta=response_meta(request))


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiEnvelope[AgentResponse],
    summary="Create an Agent",
    description=(
        "Creates a draft Agent and its created event in one transaction. Requires agent:create."
    ),
    openapi_extra={"x-required-permission": "agent:create"},
)
async def create_agent(
    request: Request,
    response: Response,
    uow: UowDependency,
    context: Annotated[TenantContext, Depends(require_permission(Permission.AGENT_CREATE))],
    payload: AgentCreateRequest,
) -> ApiEnvelope[AgentResponse]:
    service = _service(request, uow, context)
    try:
        agent = await service.create_agent(
            slug=payload.slug,
            name=payload.name,
            description=payload.description,
            agent_type=payload.agent_type,
            risk_level=payload.risk_level,
            configuration=payload.config,
        )
    except AgentDomainError as exc:
        await _raise_agent_error(exc, service, None)
    data = _agent_data(agent)
    response.status_code = status.HTTP_201_CREATED
    response.headers["ETag"] = build_etag(data.revision)
    response.headers["Location"] = f"{request.url.path}/{data.id}"
    return ApiEnvelope[AgentResponse](data=data, meta=response_meta(request))


@router.patch(
    "/{agent_id}",
    response_model=ApiEnvelope[AgentResponse],
    summary="Update Agent metadata or configuration",
    description=(
        "Updates mutable metadata/config with atomic expected-revision control. "
        "Requires agent:update and If-Match."
    ),
    openapi_extra={"x-required-permission": "agent:update"},
)
async def update_agent(
    request: Request,
    response: Response,
    uow: UowDependency,
    context: Annotated[TenantContext, Depends(require_permission(Permission.AGENT_UPDATE))],
    agent_id: Annotated[UUID, Path()],
    payload: AgentUpdateRequest,
    if_match: Annotated[str | None, Header(alias="If-Match")] = None,
) -> ApiEnvelope[AgentResponse]:
    expected_revision = parse_if_match(if_match)
    service = _service(request, uow, context)
    changes: dict[str, object] = {}
    if "name" in payload.model_fields_set:
        changes["name"] = payload.name
    if "description" in payload.model_fields_set:
        changes["description"] = payload.description
    if "agent_type" in payload.model_fields_set:
        changes["agent_type"] = payload.agent_type
    if "risk_level" in payload.model_fields_set:
        changes["risk_level"] = payload.risk_level
    if "config" in payload.model_fields_set:
        changes["configuration"] = payload.config
    try:
        agent = await service.update_agent(
            agent_id,
            expected_revision=expected_revision,
            **changes,
        )
    except AgentDomainError as exc:
        await _raise_agent_error(exc, service, agent_id)
    data = _agent_data(agent)
    response.headers["ETag"] = build_etag(data.revision)
    return ApiEnvelope[AgentResponse](data=data, meta=response_meta(request))


async def _lifecycle_route(
    *,
    request: Request,
    response: Response,
    uow: RequestUnitOfWork,
    context: TenantContext,
    agent_id: UUID,
    if_match: str | None,
    payload: LifecycleRequest | None,
    operation: str,
) -> ApiEnvelope[AgentResponse]:
    expected_revision = parse_if_match(if_match)
    service = _service(request, uow, context)
    reason = payload.reason if payload else None
    try:
        if operation == "activate":
            agent = await service.activate_agent(
                agent_id, expected_revision=expected_revision, reason=reason
            )
        elif operation == "disable":
            agent = await service.disable_agent(
                agent_id, expected_revision=expected_revision, reason=reason
            )
        elif operation == "archive":
            agent = await service.archive_agent(
                agent_id, expected_revision=expected_revision, reason=reason
            )
        else:
            agent = await service.restore_agent(
                agent_id, expected_revision=expected_revision, reason=reason
            )
    except AgentDomainError as exc:
        await _raise_agent_error(exc, service, agent_id)
    data = _agent_data(agent)
    response.headers["ETag"] = build_etag(data.revision)
    return ApiEnvelope[AgentResponse](data=data, meta=response_meta(request))


@router.post(
    "/{agent_id}/activate",
    response_model=ApiEnvelope[AgentResponse],
    summary="Activate an Agent",
    description="Requires agent:activate and If-Match.",
    openapi_extra={"x-required-permission": "agent:activate"},
)
async def activate_agent(
    request: Request,
    response: Response,
    uow: UowDependency,
    context: Annotated[TenantContext, Depends(require_permission(Permission.AGENT_ACTIVATE))],
    agent_id: Annotated[UUID, Path()],
    payload: LifecycleRequest | None = None,
    if_match: Annotated[str | None, Header(alias="If-Match")] = None,
) -> ApiEnvelope[AgentResponse]:
    return await _lifecycle_route(
        request=request,
        response=response,
        uow=uow,
        context=context,
        agent_id=agent_id,
        if_match=if_match,
        payload=payload,
        operation="activate",
    )


@router.post(
    "/{agent_id}/disable",
    response_model=ApiEnvelope[AgentResponse],
    summary="Disable an Agent",
    description="Requires agent:disable and If-Match.",
    openapi_extra={"x-required-permission": "agent:disable"},
)
async def disable_agent(
    request: Request,
    response: Response,
    uow: UowDependency,
    context: Annotated[TenantContext, Depends(require_permission(Permission.AGENT_DISABLE))],
    agent_id: Annotated[UUID, Path()],
    payload: LifecycleRequest | None = None,
    if_match: Annotated[str | None, Header(alias="If-Match")] = None,
) -> ApiEnvelope[AgentResponse]:
    return await _lifecycle_route(
        request=request,
        response=response,
        uow=uow,
        context=context,
        agent_id=agent_id,
        if_match=if_match,
        payload=payload,
        operation="disable",
    )


@router.post(
    "/{agent_id}/archive",
    response_model=ApiEnvelope[AgentResponse],
    summary="Archive an Agent",
    description="Requires agent:archive, If-Match, and a non-empty reason.",
    openapi_extra={"x-required-permission": "agent:archive"},
)
async def archive_agent(
    request: Request,
    response: Response,
    uow: UowDependency,
    context: Annotated[TenantContext, Depends(require_permission(Permission.AGENT_ARCHIVE))],
    agent_id: Annotated[UUID, Path()],
    payload: LifecycleRequest,
    if_match: Annotated[str | None, Header(alias="If-Match")] = None,
) -> ApiEnvelope[AgentResponse]:
    return await _lifecycle_route(
        request=request,
        response=response,
        uow=uow,
        context=context,
        agent_id=agent_id,
        if_match=if_match,
        payload=payload,
        operation="archive",
    )


@router.post(
    "/{agent_id}/restore",
    response_model=ApiEnvelope[AgentResponse],
    summary="Restore an archived Agent",
    description=(
        "Restores an archived Agent to draft. Requires agent:restore, If-Match, and a reason."
    ),
    openapi_extra={"x-required-permission": "agent:restore"},
)
async def restore_agent(
    request: Request,
    response: Response,
    uow: UowDependency,
    context: Annotated[TenantContext, Depends(require_permission(Permission.AGENT_RESTORE))],
    agent_id: Annotated[UUID, Path()],
    payload: LifecycleRequest,
    if_match: Annotated[str | None, Header(alias="If-Match")] = None,
) -> ApiEnvelope[AgentResponse]:
    return await _lifecycle_route(
        request=request,
        response=response,
        uow=uow,
        context=context,
        agent_id=agent_id,
        if_match=if_match,
        payload=payload,
        operation="restore",
    )


@router.get(
    "/{agent_id}/events",
    response_model=ApiEnvelope[AgentEventListData],
    summary="List Agent events",
    description="Returns append-only Agent events. Requires audit:read.",
    openapi_extra={"x-required-permission": "audit:read"},
)
async def list_agent_events(
    request: Request,
    uow: UowDependency,
    context: Annotated[TenantContext, Depends(require_permission(Permission.AUDIT_READ))],
    agent_id: Annotated[UUID, Path()],
    page_size: Annotated[int, Query(ge=1, le=100)] = 50,
    cursor: Annotated[str | None, Query(max_length=512)] = None,
) -> ApiEnvelope[AgentEventListData]:
    service = _service(request, uow, context)
    try:
        page = await service.list_events_page(
            agent_id,
            page_size=page_size,
            cursor=decode_event_cursor(cursor),
        )
    except AgentDomainError as exc:
        await _raise_agent_error(exc, service, agent_id)
    data = AgentEventListData(
        items=[AgentEventResponse.from_event(event) for event in page.items],
        next_cursor=encode_event_cursor(page.next_cursor) if page.next_cursor else None,
        has_more=page.has_more,
    )
    return ApiEnvelope[AgentEventListData](data=data, meta=response_meta(request))
