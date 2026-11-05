from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, Request

from app.api.deps import get_agents_service
from app.core.errors import AppError
from app.core.responses import response_meta
from app.schemas.agents import (
    Agent,
    AgentDetailData,
    AgentListData,
    AgentStatus,
    RiskLevel,
)
from app.schemas.common import ApiEnvelope
from app.services.agents import AgentCatalogService

router = APIRouter(prefix="/agents", tags=["agents"])

AgentServiceDependency = Annotated[AgentCatalogService, Depends(get_agents_service)]


@router.get(
    "",
    response_model=ApiEnvelope[AgentListData],
    summary="List read-only seed agents",
    description=(
        "Phase 1-A exposes a version-controlled read-only seed inventory. This endpoint does "
        "not represent a live agent registry or runtime."
    ),
)
async def list_agents(
    request: Request,
    service: AgentServiceDependency,
    status: Annotated[
        AgentStatus | None,
        Query(description="Filter by reference state"),
    ] = None,
    risk: Annotated[
        RiskLevel | None,
        Query(description="Filter by declared risk level"),
    ] = None,
    search: Annotated[str | None, Query(min_length=1, max_length=120)] = None,
) -> ApiEnvelope[AgentListData]:
    data = service.list_agents(status=status, risk=risk, search=search)
    return ApiEnvelope[AgentListData](data=data, meta=response_meta(request))


@router.get(
    "/{agent_id}",
    response_model=ApiEnvelope[AgentDetailData],
    summary="Get a read-only seed agent",
    description="Returns one record from the Phase 1-A read-only seed inventory.",
)
async def get_agent(
    request: Request,
    service: AgentServiceDependency,
    agent_id: Annotated[
        str,
        Path(min_length=2, max_length=80, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$"),
    ],
) -> ApiEnvelope[AgentDetailData]:
    agent: Agent | None = service.get_agent(agent_id)
    if agent is None:
        raise AppError(
            status_code=404,
            code="agent_not_found",
            message="The requested agent is not present in the Phase 1-A seed inventory.",
        )
    return ApiEnvelope[AgentDetailData](
        data=AgentDetailData(agent=agent, notice=service.notice),
        meta=response_meta(request),
    )
