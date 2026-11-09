from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router
from app.core.config import get_app_settings
from app.core.database import build_engine, build_session_factory
from app.core.database_security import verify_runtime_database_role
from app.core.errors import register_exception_handlers
from app.core.logging import configure_logging
from app.core.middleware import RequestContextMiddleware
from app.core.security import build_jwt_validator
from app.services.health import HealthService

logger = logging.getLogger(__name__)
settings = get_app_settings()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    configure_logging(settings.log_level)
    engine = build_engine(settings)
    try:
        # The dedicated PostgreSQL integration suite calls this check directly
        # against real roles. Unit-test clients replace this function with a
        # test-only stub in conftest; production always executes the real check.
        runtime_role_report = await verify_runtime_database_role(engine, settings)

        session_factory = build_session_factory(engine)
        jwt_validator = build_jwt_validator(settings)
        health_service = HealthService(
            engine=engine,
            redis_url=settings.redis_url,
            opa_url=settings.opa_url,
            timeout_seconds=settings.readiness_timeout_seconds,
            settings=settings,
        )

        app.state.settings = settings
        app.state.engine = engine
        app.state.session_factory = session_factory
        app.state.jwt_validator = jwt_validator
        app.state.health_service = health_service
        app.state.runtime_role_report = runtime_role_report

        logger.info(
            "Enterprise Agent OS API started",
            extra={
                "environment": settings.environment,
                "version": settings.app_version,
            },
        )
        yield
    finally:
        await engine.dispose()
        logger.info("Enterprise Agent OS API stopped")


docs_enabled = settings.environment != "production"

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "Enterprise Agent OS API. Identity, tenant-isolated Agent Registry, MCP gateway, "
        "policy management, approvals, and runtime execution are outside this surface."
    ),
    lifespan=lifespan,
    docs_url="/docs" if docs_enabled else None,
    redoc_url=None,
    openapi_url="/openapi.json" if docs_enabled else None,
)

app.add_middleware(RequestContextMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
    allow_headers=[
        "Accept",
        "Content-Type",
        "Authorization",
        "X-Request-ID",
        "X-Tenant-ID",
        "If-Match",
        "Idempotency-Key",
    ],
    expose_headers=["X-Request-ID", "ETag"],
)

register_exception_handlers(app)
app.include_router(api_router, prefix=settings.api_v1_prefix)
