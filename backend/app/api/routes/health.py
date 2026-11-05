from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Request

from app.api.deps import get_health_service
from app.core.errors import AppError
from app.core.responses import response_meta
from app.schemas.common import ApiEnvelope
from app.schemas.health import LivenessData, ReadinessData
from app.services.health import HealthService

router = APIRouter(tags=["health"])

HealthServiceDependency = Annotated[HealthService, Depends(get_health_service)]


@router.get(
    "/health",
    response_model=ApiEnvelope[LivenessData],
    summary="Process liveness",
    description=(
        "Confirms that the API process can serve requests. It does not assert dependency health."
    ),
)
async def liveness(
    request: Request,
    service: HealthServiceDependency,
) -> ApiEnvelope[LivenessData]:
    return ApiEnvelope[LivenessData](data=service.liveness(), meta=response_meta(request))


@router.get(
    "/health/ready",
    response_model=ApiEnvelope[ReadinessData],
    summary="Dependency readiness",
    description=(
        "Actively probes PostgreSQL, Redis, and OPA with bounded timeouts. Returns HTTP 503 "
        "with per-dependency checks when any dependency is unavailable."
    ),
    responses={503: {"description": "One or more dependencies are unavailable"}},
)
async def readiness(
    request: Request,
    service: HealthServiceDependency,
) -> ApiEnvelope[ReadinessData]:
    report = await service.readiness()
    if report.status != "ready":
        raise AppError(
            status_code=503,
            code="dependencies_not_ready",
            message="One or more required dependencies are unavailable.",
            details={
                "status": report.status,
                "checks": [check.model_dump(mode="json") for check in report.checks],
                "checked_at": report.checked_at.isoformat(),
            },
        )
    return ApiEnvelope[ReadinessData](data=report, meta=response_meta(request))
