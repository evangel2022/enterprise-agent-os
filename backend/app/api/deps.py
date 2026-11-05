from __future__ import annotations

from typing import cast

from fastapi import Request

from app.services.agents import AgentCatalogService
from app.services.health import HealthService


def get_health_service(request: Request) -> HealthService:
    return cast(HealthService, request.app.state.health_service)


def get_agents_service(request: Request) -> AgentCatalogService:
    return cast(AgentCatalogService, request.app.state.agents_service)
