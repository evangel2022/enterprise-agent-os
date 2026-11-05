from __future__ import annotations

import os

# Configuration is loaded before any app import. These are test-only values and
# are deliberately not usable for a deployed environment.
os.environ.setdefault("ENVIRONMENT", "test")
os.environ.setdefault("POSTGRES_PASSWORD", "test-only-database-password")
os.environ.setdefault("POSTGRES_DB", "enterprise_agent_os_test")
os.environ.setdefault("REDIS_URL", "redis://127.0.0.1:6399/15")
os.environ.setdefault("OPA_URL", "http://127.0.0.1:8199")
os.environ.setdefault("READINESS_TIMEOUT_SECONDS", "0.25")

from collections.abc import AsyncIterator, Iterator
from datetime import UTC, datetime
from uuid import UUID

import pytest
import pytest_asyncio
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.core.security import AuthenticatedPrincipal, require_authenticated_principal
from app.domain.models import Base
from app.main import app
from app.schemas.health import DependencyCheck, LivenessData, ReadinessData

TEST_PASSWORD = os.environ["POSTGRES_PASSWORD"]


@pytest.fixture
def client() -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def authenticated_client() -> Iterator[TestClient]:
    principal = AuthenticatedPrincipal(
        user_id=UUID("11111111-1111-1111-1111-111111111111"),
        is_active=True,
    )
    app.dependency_overrides[require_authenticated_principal] = lambda: principal
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.pop(require_authenticated_principal, None)


@pytest_asyncio.fixture
async def sqlite_session() -> AsyncIterator[AsyncSession]:
    engine = create_async_engine(
        "sqlite+aiosqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as session:
        yield session
    await engine.dispose()


class StubHealthService:
    def __init__(self, readiness_report: ReadinessData) -> None:
        self._report = readiness_report

    def liveness(self) -> LivenessData:
        return LivenessData(
            service="enterprise-agent-os-api",
            version="0.1.0",
            environment="test",
            timestamp=datetime.now(UTC),
        )

    async def readiness(self) -> ReadinessData:
        return self._report


@pytest.fixture
def ready_health_report() -> ReadinessData:
    return ReadinessData(
        status="ready",
        checks=[
            DependencyCheck(
                name="postgresql",
                status="up",
                latency_ms=1.2,
                detail="PostgreSQL accepted a SELECT 1 query.",
            ),
            DependencyCheck(
                name="redis",
                status="up",
                latency_ms=0.4,
                detail="Redis replied to PING.",
            ),
            DependencyCheck(
                name="opa",
                status="up",
                latency_ms=2.1,
                detail="OPA health endpoint returned HTTP 200.",
            ),
        ],
    )
