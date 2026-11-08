from __future__ import annotations

import os

# Configuration is loaded before any app import. These are test-only values and
# are deliberately not usable for a deployed environment.
os.environ.setdefault("ENVIRONMENT", "test")
os.environ.setdefault("POSTGRES_USER", "eaos")
os.environ.setdefault("POSTGRES_PASSWORD", "test-only-database-password")
os.environ.setdefault("APP_DB_USER", "eaos_app")
os.environ.setdefault("APP_DB_PASSWORD", "test-only-app-database-password")
os.environ.setdefault("POSTGRES_DB", "enterprise_agent_os_test")
os.environ.setdefault("REDIS_URL", "redis://127.0.0.1:6399/15")
os.environ.setdefault("OPA_URL", "http://127.0.0.1:8199")
os.environ.setdefault("READINESS_TIMEOUT_SECONDS", "0.25")
os.environ.setdefault(
    "OIDC_ISSUER_URL",
    "http://localhost:8180/realms/enterprise-agent-os-test",
)
os.environ.setdefault("OIDC_AUDIENCE", "enterprise-agent-os-api")
os.environ.setdefault(
    "OIDC_JWKS_URL",
    "http://localhost:8180/realms/enterprise-agent-os-test/protocol/openid-connect/certs",
)

from collections.abc import AsyncIterator, Iterator
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

import pytest
import pytest_asyncio
from fastapi.testclient import TestClient
from sqlalchemy.engine import URL
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import StaticPool

from app import main as app_main
from app.core.config import (
    TestMigrationSettings,
    TestRuntimeSettings,
    TestTargetSettings,
    get_test_migration_settings_if_present,
    get_test_runtime_settings,
    get_test_target_settings,
)
from app.core.security import AuthenticatedPrincipal, require_authenticated_principal
from app.domain.models import Base
from app.main import app
from app.schemas.health import DependencyCheck, LivenessData, ReadinessData

TEST_PASSWORD = os.environ["POSTGRES_PASSWORD"]


@pytest.fixture(autouse=True)
def stub_runtime_database_role_check(monkeypatch: pytest.MonkeyPatch) -> None:
    """Unit tests use SQLite and have no real PostgreSQL startup target."""

    async def _stub(*args: object, **kwargs: object) -> None:
        return None

    monkeypatch.setattr(app_main, "verify_runtime_database_role", _stub)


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


@dataclass(frozen=True, slots=True)
class PgSeedPlan:
    """Synthetic identifiers used by the PostgreSQL harness in F2."""

    run_id: str
    tenant_a: UUID
    tenant_b: UUID
    user_a: UUID
    user_b: UUID


def _pg_harness_configured() -> bool:
    return any(key.startswith("EAOS_TEST_") for key in os.environ)


@pytest.fixture
def pg_target() -> TestTargetSettings:
    if not _pg_harness_configured():
        pytest.skip("PostgreSQL test harness is not configured")
    return get_test_target_settings()


@pytest_asyncio.fixture
async def pg_runtime_engine(pg_target: TestTargetSettings) -> AsyncIterator[AsyncEngine]:
    settings: TestRuntimeSettings = get_test_runtime_settings()
    url = URL.create(
        drivername="postgresql+asyncpg",
        username=settings.user,
        password=settings.password.get_secret_value(),
        host=settings.target.host,
        port=settings.target.port,
        database=settings.target.database,
    )
    engine = create_async_engine(url, pool_pre_ping=True)
    try:
        yield engine
    finally:
        await engine.dispose()


@pytest_asyncio.fixture
async def pg_migration_engine(pg_target: TestTargetSettings) -> AsyncIterator[AsyncEngine]:
    settings: TestMigrationSettings | None = get_test_migration_settings_if_present()
    if settings is None:
        pytest.skip("PostgreSQL migration harness is not configured")
    url = URL.create(
        drivername="postgresql+asyncpg",
        username=settings.user,
        password=settings.password.get_secret_value(),
        host=settings.target.host,
        port=settings.target.port,
        database=settings.target.database,
    )
    engine = create_async_engine(url, pool_pre_ping=True)
    try:
        yield engine
    finally:
        await engine.dispose()


@pytest.fixture
def pg_seed(pg_target: TestTargetSettings) -> PgSeedPlan:
    return PgSeedPlan(
        run_id=pg_target.run_id,
        tenant_a=UUID("00000000-0000-0000-0000-0000000000a1"),
        tenant_b=UUID("00000000-0000-0000-0000-0000000000b1"),
        user_a=UUID("00000000-0000-0000-0000-0000000000a2"),
        user_b=UUID("00000000-0000-0000-0000-0000000000b2"),
    )


@pytest.fixture
def pg_api_client(pg_target: TestTargetSettings) -> TestClient:
    pytest.skip("PostgreSQL API client is implemented in R3-F2")
    raise AssertionError("unreachable")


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
