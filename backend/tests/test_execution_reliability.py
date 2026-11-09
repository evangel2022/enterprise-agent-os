from __future__ import annotations

import asyncio
import os
import uuid
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock

import pytest
import pytest_asyncio
from sqlalchemy import text
from sqlalchemy.engine import URL
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.tenancy import TenantContext
from app.domain.models import Agent, AgentStatus
from app.runtime.base import RuntimeExecutionError, RuntimeResult
from app.services.agent_service import AgentService
from app.services.execution_recovery import ExecutionRecoveryService
from app.services.execution_service import (
    AgentNotActiveError,
    DispatchRejectedError,
    ExecutionService,
    IdempotencyConflictError,
)

pytestmark = pytest.mark.skipif(
    not os.environ.get("EAOS_E2_TEST_PG"),
    reason="EAOS PostgreSQL reliability harness is not configured",
)

TENANT_ID = uuid.UUID(
    os.environ.get("EAOS_E2_TEST_TENANT_ID", "00000000-0000-0000-0000-000000000000")
)
USER_ID = uuid.UUID(
    os.environ.get("EAOS_E2_TEST_USER_ID", "00000000-0000-0000-0000-000000000000")
)
AGENT_ID = uuid.UUID(
    os.environ.get("EAOS_E2_TEST_AGENT_ID", "00000000-0000-0000-0000-000000000000")
)


class FakeRuntime:
    provider = "test"
    model = "test-runtime"

    def __init__(self, *, fail: bool = False) -> None:
        self.calls = 0
        self.fail = fail

    async def execute(self, *, agent: Agent, input_payload: dict[str, object]) -> RuntimeResult:
        self.calls += 1
        if self.fail:
            raise RuntimeExecutionError(
                "test provider failure",
                code="test_provider_failure",
                provider=self.provider,
                model=self.model,
            )
        return RuntimeResult(
            output={"content": "test response", "agent_id": str(agent.id)},
            provider=self.provider,
            model=self.model,
            provider_request_id=f"test-{uuid.uuid4()}",
            prompt_tokens=1,
            completion_tokens=1,
            total_tokens=2,
            latency_ms=1,
        )


@pytest_asyncio.fixture
async def factory() -> async_sessionmaker[AsyncSession]:
    engine = create_async_engine(
        URL.create(
            drivername="postgresql+asyncpg",
            username=os.environ.get("APP_DB_USER", "eaos_app"),
            password=os.environ["APP_DB_PASSWORD"],
            host=os.environ.get("POSTGRES_HOST", "127.0.0.1"),
            port=int(os.environ.get("POSTGRES_PORT", "5432")),
            database=os.environ.get("POSTGRES_DB", "enterprise_agent_os"),
        ),
        pool_pre_ping=True,
    )
    try:
        yield async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
    finally:
        await engine.dispose()


@pytest_asyncio.fixture
async def recovery_factory() -> async_sessionmaker[AsyncSession]:
    password = os.environ.get("RECOVERY_DB_PASSWORD")
    if not password:
        pytest.skip("Recovery worker PostgreSQL identity is not configured")
    engine = create_async_engine(
        URL.create(
            drivername="postgresql+asyncpg",
            username="eaos_recovery",
            password=password,
            host=os.environ.get("POSTGRES_HOST", "127.0.0.1"),
            port=int(os.environ.get("POSTGRES_PORT", "5432")),
            database=os.environ.get("POSTGRES_DB", "enterprise_agent_os"),
        ),
        pool_pre_ping=True,
    )
    try:
        yield async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
    finally:
        await engine.dispose()


def _context() -> TenantContext:
    return TenantContext(
        user_id=USER_ID,
        tenant_id=TENANT_ID,
        membership_id=uuid.uuid4(),
        role="owner",
    )


async def _set_context(session: AsyncSession) -> None:
    await session.execute(
        text("SELECT set_config('eaos.user_id', :value, true)"),
        {"value": str(USER_ID)},
    )
    await session.execute(
        text("SELECT set_config('eaos.tenant_id', :value, true)"),
        {"value": str(TENANT_ID)},
    )


async def _agent(factory: async_sessionmaker[AsyncSession]) -> Agent:
    async with factory() as session:
        async with session.begin():
            await _set_context(session)
            return await session.get(Agent, AGENT_ID)


async def _make_disabled_agent(factory: async_sessionmaker[AsyncSession]) -> Agent:
    async with factory() as session:
        async with session.begin():
            await _set_context(session)
            service = AgentService(session, _context(), "test-disabled")
            agent = await service.create_agent(
                slug=f"e2-disabled-{uuid.uuid4().hex[:12]}",
                name="E2 disabled Agent",
                description="Reliability test fixture",
                agent_type="assistant",
                risk_level="low",
                configuration={"schema_version": 1},
            )
            return await service.disable_agent(
                agent.id,
                expected_revision=agent.revision,
                reason="E2 reliability test",
            )


async def _make_archived_agent(factory: async_sessionmaker[AsyncSession]) -> Agent:
    async with factory() as session:
        async with session.begin():
            await _set_context(session)
            service = AgentService(session, _context(), "test-archived")
            agent = await service.create_agent(
                slug=f"e2-archived-{uuid.uuid4().hex[:12]}",
                name="E2 archived Agent",
                description="Reliability test fixture",
                agent_type="assistant",
                risk_level="low",
                configuration={"schema_version": 1},
            )
            return await service.archive_agent(
                agent.id,
                expected_revision=agent.revision,
                reason="E2 reliability test",
            )


async def _seed_run(
    factory: async_sessionmaker[AsyncSession],
    *,
    status: str,
    age_seconds: int,
    dispatched: bool = False,
) -> uuid.UUID:
    run_id = uuid.uuid4()
    created_at = datetime.now(UTC) - timedelta(seconds=age_seconds)
    started_at = created_at if status == "running" else None
    async with factory() as session:
        async with session.begin():
            await _set_context(session)
            await session.execute(
                text(
                    """
                    INSERT INTO execution_runs
                        (id, tenant_id, agent_id, agent_revision, actor_user_id,
                         request_id, trace_id, status, input, provider, model,
                         created_at, started_at, provider_dispatched_at)
                    VALUES
                        (:id, :tenant_id, :agent_id, 15, :actor_user_id,
                         :request_id, :trace_id, 'queued', CAST(:input AS jsonb),
                         'test', 'test-runtime', :created_at, NULL, NULL)
                    """
                ),
                {
                    "id": run_id,
                    "tenant_id": TENANT_ID,
                    "agent_id": AGENT_ID,
                    "actor_user_id": USER_ID,
                    "request_id": f"e2-seed-{run_id}",
                    "trace_id": uuid.uuid4(),
                    "input": '{"message":"seed"}',
                    "created_at": created_at,
                },
            )
            if status == "running":
                await session.execute(
                    text(
                        """
                        UPDATE execution_runs
                        SET status = 'running', started_at = :started_at
                        WHERE id = :id
                        """
                    ),
                    {"id": run_id, "started_at": started_at},
                )
            if dispatched:
                await session.execute(
                    text(
                        "UPDATE execution_runs SET provider_dispatched_at = :ts WHERE id = :id"
                    ),
                    {"id": run_id, "ts": started_at},
                )
    return run_id


async def _run_status(factory: async_sessionmaker[AsyncSession], run_id: uuid.UUID) -> str:
    async with factory() as session:
        async with session.begin():
            await _set_context(session)
            status = (
                await session.execute(
                    text("SELECT status FROM execution_runs WHERE id = :id"),
                    {"id": run_id},
                )
            ).scalar_one()
            return str(status)


async def _run_count(factory: async_sessionmaker[AsyncSession]) -> int:
    async with factory() as session:
        async with session.begin():
            await _set_context(session)
            return int(
                (
                    await session.execute(text("SELECT count(*) FROM execution_runs"))
                ).scalar_one()
            )


@pytest.mark.asyncio
class MarkerCheckingRuntime(FakeRuntime):
    def __init__(
        self,
        *,
        factory: async_sessionmaker[AsyncSession],
        key: str,
    ) -> None:
        super().__init__()
        self.factory = factory
        self.key = key
        self.marker_seen = False

    async def execute(self, *, agent: Agent, input_payload: dict[str, object]) -> RuntimeResult:
        async with self.factory() as session:
            async with session.begin():
                await _set_context(session)
                marker = (
                    await session.execute(
                        text(
                            "SELECT provider_dispatched_at FROM execution_runs "
                            "WHERE idempotency_key = :key"
                        ),
                        {"key": self.key},
                    )
                ).scalar_one()
                self.marker_seen = marker is not None
        return await super().execute(agent=agent, input_payload=input_payload)


async def test_idempotent_replay_and_conflicts(factory: async_sessionmaker[AsyncSession]) -> None:
    agent = await _agent(factory)
    runtime = FakeRuntime()
    key = f"e2-{uuid.uuid4()}"
    service = ExecutionService(factory, _context(), "test-request", runtime=runtime)

    first = await service.execute(
        agent=agent,
        input_payload={"message": "hello"},
        idempotency_key=key,
    )
    second = await service.execute(
        agent=agent,
        input_payload={"message": "hello"},
        idempotency_key=key,
    )
    assert first.id == second.id
    assert runtime.calls == 1

    with pytest.raises(IdempotencyConflictError):
        await service.execute(
            agent=agent,
            input_payload={"message": "different"},
            idempotency_key=key,
        )

    other_agent = Agent(
        id=uuid.uuid4(),
        tenant_id=agent.tenant_id,
        slug=f"other-{uuid.uuid4().hex[:12]}",
        name="Other Agent",
        description="Different Agent",
        agent_type="assistant",
        status=AgentStatus.ACTIVE,
        risk_level="low",
        configuration={"schema_version": 1},
        revision=1,
        created_by=USER_ID,
        updated_by=USER_ID,
    )
    with pytest.raises(IdempotencyConflictError):
        await service.execute(
            agent=other_agent,
            input_payload={"message": "hello"},
            idempotency_key=key,
        )
    assert runtime.calls == 1


@pytest.mark.asyncio
async def test_different_key_creates_new_run_and_dispatch_marker(
    factory: async_sessionmaker[AsyncSession],
) -> None:
    agent = await _agent(factory)
    runtime = FakeRuntime()
    service = ExecutionService(factory, _context(), "test-request", runtime=runtime)
    first = await service.execute(
        agent=agent,
        input_payload={"message": "one"},
        idempotency_key=f"e2-{uuid.uuid4()}",
    )
    second = await service.execute(
        agent=agent,
        input_payload={"message": "one"},
        idempotency_key=f"e2-{uuid.uuid4()}",
    )
    assert first.id != second.id
    assert runtime.calls == 2

    async with factory() as session:
        async with session.begin():
            await _set_context(session)
            dispatched = (
                await session.execute(
                    text("SELECT provider_dispatched_at FROM execution_runs WHERE id = :id"),
                    {"id": first.id},
                )
            ).scalar_one()
            assert dispatched is not None


@pytest.mark.asyncio
async def test_concurrent_idempotency_uses_database_uniqueness(
    factory: async_sessionmaker[AsyncSession],
) -> None:
    agent = await _agent(factory)
    runtime = FakeRuntime()
    key = f"e2-concurrent-{uuid.uuid4()}"
    services = [
        ExecutionService(factory, _context(), f"test-{i}", runtime=runtime)
        for i in range(2)
    ]
    results = await asyncio.gather(
        *[
            service.execute(
                agent=agent,
                input_payload={"message": "concurrent"},
                idempotency_key=key,
            )
            for service in services
        ]
    )
    assert results[0].id == results[1].id
    assert runtime.calls == 1


@pytest.mark.asyncio
async def test_dispatch_marker_is_committed_before_provider_call(
    factory: async_sessionmaker[AsyncSession],
) -> None:
    agent = await _agent(factory)
    key = f"e2-marker-{uuid.uuid4()}"
    runtime = MarkerCheckingRuntime(factory=factory, key=key)
    service = ExecutionService(factory, _context(), "test-marker", runtime=runtime)
    run = await service.execute(
        agent=agent,
        input_payload={"message": "marker"},
        idempotency_key=key,
    )
    assert str(run.status) == "succeeded"
    assert runtime.marker_seen is True


async def test_dispatch_rejection_does_not_call_provider(
    factory: async_sessionmaker[AsyncSession],
) -> None:
    agent = await _agent(factory)
    runtime = FakeRuntime()
    service = ExecutionService(factory, _context(), "test-dispatch", runtime=runtime)
    service._store.mark_dispatched = AsyncMock(return_value=False)  # type: ignore[method-assign]
    with pytest.raises(DispatchRejectedError):
        await service.execute(
            agent=agent,
            input_payload={"message": "no dispatch"},
            idempotency_key=f"e2-dispatch-{uuid.uuid4()}",
        )
    assert runtime.calls == 0


async def test_archived_agent_cannot_create_run(
    factory: async_sessionmaker[AsyncSession],
) -> None:
    archived = await _make_archived_agent(factory)
    runtime = FakeRuntime()
    service = ExecutionService(factory, _context(), "test-archived", runtime=runtime)
    with pytest.raises(AgentNotActiveError):
        await service.execute(
            agent=archived,
            input_payload={"message": "blocked"},
            idempotency_key=f"e2-archived-{uuid.uuid4()}",
        )
    assert runtime.calls == 0


async def test_no_idempotency_key_keeps_legacy_new_run_behavior(
    factory: async_sessionmaker[AsyncSession],
) -> None:
    agent = await _agent(factory)
    runtime = FakeRuntime()
    service = ExecutionService(factory, _context(), "test-legacy", runtime=runtime)
    first = await service.execute(agent=agent, input_payload={"message": "legacy"})
    second = await service.execute(agent=agent, input_payload={"message": "legacy"})
    assert first.id != second.id
    assert runtime.calls == 2


async def test_queued_to_failed_is_allowed(
    factory: async_sessionmaker[AsyncSession],
) -> None:
    run_id = await _seed_run(factory, status="queued", age_seconds=0)
    async with factory() as session:
        async with session.begin():
            await _set_context(session)
            await session.execute(
                text(
                    "UPDATE execution_runs SET status = 'failed', "
                    "error = CAST('{\"code\":\"test_failure\"}' AS jsonb), "
                    "started_at = now(), completed_at = now() WHERE id = :id"
                ),
                {"id": run_id},
            )
    assert str(await _run_status(factory, run_id)) == "failed"


async def test_queued_to_succeeded_is_rejected_by_trigger(
    factory: async_sessionmaker[AsyncSession],
) -> None:
    run_id = await _seed_run(factory, status="queued", age_seconds=0)
    with pytest.raises(DBAPIError):
        async with factory() as session:
            async with session.begin():
                await _set_context(session)
                await session.execute(
                    text(
                        "UPDATE execution_runs SET status = 'succeeded', "
                        "output = CAST('{}' AS jsonb), completed_at = now() "
                        "WHERE id = :id"
                    ),
                    {"id": run_id},
                )


async def test_runtime_failure_persists_failed_run(
    factory: async_sessionmaker[AsyncSession],
) -> None:
    agent = await _agent(factory)
    runtime = FakeRuntime(fail=True)
    service = ExecutionService(factory, _context(), "test-failure", runtime=runtime)
    run = await service.execute(
        agent=agent,
        input_payload={"message": "fail"},
        idempotency_key=f"e2-fail-{uuid.uuid4()}",
    )
    assert str(run.status) == "failed"
    assert run.error is not None
    assert run.error["code"] == "test_provider_failure"
    assert runtime.calls == 1
    assert run.provider_dispatched_at is not None


@pytest.mark.asyncio
async def test_disabled_agent_cannot_create_run(
    factory: async_sessionmaker[AsyncSession],
) -> None:
    disabled = await _make_disabled_agent(factory)
    runtime = FakeRuntime()
    service = ExecutionService(factory, _context(), "test-disabled", runtime=runtime)
    with pytest.raises(AgentNotActiveError):
        await service.execute(
            agent=disabled,
            input_payload={"message": "blocked"},
            idempotency_key=f"e2-disabled-{uuid.uuid4()}",
        )
    assert runtime.calls == 0


@pytest.mark.asyncio
async def test_recovery_marks_stale_runs_without_provider(
    factory: async_sessionmaker[AsyncSession],
    recovery_factory: async_sessionmaker[AsyncSession],
) -> None:
    queued = await _seed_run(factory, status="queued", age_seconds=7200)
    running = await _seed_run(factory, status="running", age_seconds=7200)
    dispatched = await _seed_run(
        factory,
        status="running",
        age_seconds=7200,
        dispatched=True,
    )
    fresh = await _seed_run(factory, status="running", age_seconds=0)

    service = ExecutionRecoveryService(recovery_factory)
    before_count = await _run_count(factory)
    stats = await service.recover_once()
    after_count = await _run_count(factory)

    assert str(await _run_status(factory, queued)) == "failed"
    assert str(await _run_status(factory, running)) == "failed"
    assert str(await _run_status(factory, dispatched)) == "failed"
    assert str(await _run_status(factory, fresh)) == "running"
    assert stats.total >= 3
    assert after_count == before_count


async def test_concurrent_recovery_is_idempotent(
    factory: async_sessionmaker[AsyncSession],
    recovery_factory: async_sessionmaker[AsyncSession],
) -> None:
    first = await _seed_run(factory, status="queued", age_seconds=7200)
    second = await _seed_run(factory, status="queued", age_seconds=7200)

    service = ExecutionRecoveryService(recovery_factory)
    before_count = await _run_count(factory)
    await asyncio.gather(service.recover_once(), service.recover_once())
    after_count = await _run_count(factory)

    assert str(await _run_status(factory, first)) == "failed"
    assert str(await _run_status(factory, second)) == "failed"
    assert after_count == before_count


@pytest.mark.asyncio
async def test_status_trigger_rejects_terminal_regression(
    factory: async_sessionmaker[AsyncSession],
) -> None:
    run_id = await _seed_run(factory, status="running", age_seconds=0)
    async with factory() as session:
        async with session.begin():
            await _set_context(session)
            await session.execute(
                text(
                    """
                    UPDATE execution_runs
                    SET status = 'succeeded',
                        output = CAST('{}' AS jsonb),
                        completed_at = now()
                    WHERE id = :id
                    """
                ),
                {"id": run_id},
            )
    with pytest.raises(DBAPIError):
        async with factory() as session:
            async with session.begin():
                await _set_context(session)
                await session.execute(
                    text("UPDATE execution_runs SET status = 'running' WHERE id = :id"),
                    {"id": run_id},
                )
