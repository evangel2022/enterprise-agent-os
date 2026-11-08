from __future__ import annotations

import logging
from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import AppSettings
from app.core.tenancy import TenantContext
from app.domain.models import Agent, ExecutionRun, ExecutionStatus
from app.runtime.base import AgentRuntime, RuntimeExecutionError, RuntimeResult
from app.runtime.factory import build_runtime

logger = logging.getLogger(__name__)


class ExecutionRunStore:
    """Persist each run transition in its own committed transaction.

    This deliberately does not use the request UoW transaction: a runtime
    failure must leave a failed run behind rather than rolling the run row back.
    The GUCs are set transaction-locally in every short session.
    """

    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        *,
        tenant_id: UUID,
        actor_user_id: UUID,
    ) -> None:
        self._session_factory = session_factory
        self._tenant_id = tenant_id
        self._actor_user_id = actor_user_id

    async def _set_context(self, session: AsyncSession) -> None:
        await session.execute(
            text("SELECT set_config('eaos.user_id', :value, true)"),
            {"value": str(self._actor_user_id)},
        )
        await session.execute(
            text("SELECT set_config('eaos.tenant_id', :value, true)"),
            {"value": str(self._tenant_id)},
        )

    async def create(
        self,
        *,
        agent: Agent,
        request_id: str,
        trace_id: UUID,
        input_payload: dict[str, object],
        provider: str,
        model: str,
    ) -> ExecutionRun:
        async with self._session_factory() as session:
            async with session.begin():
                await self._set_context(session)
                run = ExecutionRun(
                    tenant_id=self._tenant_id,
                    agent_id=agent.id,
                    agent_revision=agent.revision,
                    actor_user_id=self._actor_user_id,
                    request_id=request_id,
                    trace_id=trace_id,
                    status=ExecutionStatus.QUEUED,
                    input_payload=input_payload,
                    provider=provider,
                    model=model,
                )
                session.add(run)
                await session.flush()
                await session.refresh(run)
            return run

    async def mark_running(self, run_id: UUID) -> None:
        async with self._session_factory() as session:
            async with session.begin():
                await self._set_context(session)
                run = await session.get(ExecutionRun, run_id)
                if run is None or run.status is not ExecutionStatus.QUEUED:
                    raise RuntimeError("Execution run is not queued.")
                run.status = ExecutionStatus.RUNNING
                run.started_at = datetime.now(UTC)

    async def succeed(self, run_id: UUID, result: RuntimeResult) -> ExecutionRun:
        async with self._session_factory() as session:
            async with session.begin():
                await self._set_context(session)
                run = await session.get(ExecutionRun, run_id)
                if run is None or run.status is not ExecutionStatus.RUNNING:
                    raise RuntimeError("Execution run is not running.")
                run.status = ExecutionStatus.SUCCEEDED
                run.output_payload = result.output
                run.provider = result.provider
                run.model = result.model
                run.provider_request_id = result.provider_request_id
                run.prompt_tokens = result.prompt_tokens
                run.completion_tokens = result.completion_tokens
                run.total_tokens = result.total_tokens
                run.latency_ms = result.latency_ms
                run.completed_at = datetime.now(UTC)
                await session.flush()
                await session.refresh(run)
            return run

    async def fail(
        self,
        run_id: UUID,
        error: dict[str, object],
        *,
        provider: str | None,
        model: str | None,
    ) -> ExecutionRun:
        async with self._session_factory() as session:
            async with session.begin():
                await self._set_context(session)
                run = await session.get(ExecutionRun, run_id)
                if run is None or run.status not in (
                    ExecutionStatus.QUEUED,
                    ExecutionStatus.RUNNING,
                ):
                    raise RuntimeError("Execution run is already terminal.")
                now = datetime.now(UTC)
                if run.started_at is None:
                    run.started_at = now
                run.status = ExecutionStatus.FAILED
                run.error = error
                run.provider = provider
                run.model = model
                run.completed_at = now
                await session.flush()
                await session.refresh(run)
            return run


class ExecutionService:
    """Validate and execute one deterministic Agent run."""

    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        context: TenantContext,
        request_id: str,
        runtime: AgentRuntime | None = None,
        settings: AppSettings | None = None,
    ) -> None:
        self._store = ExecutionRunStore(
            session_factory,
            tenant_id=context.tenant_id,
            actor_user_id=context.user_id,
        )
        self._runtime = runtime
        self._settings = settings
        self._request_id = request_id

    async def execute(
        self,
        *,
        agent: Agent,
        input_payload: dict[str, object],
    ) -> ExecutionRun:
        trace_id = uuid4()
        runtime = self._runtime or build_runtime(agent, self._settings)
        run = await self._store.create(
            agent=agent,
            request_id=self._request_id,
            trace_id=trace_id,
            input_payload=input_payload,
            provider=runtime.provider,
            model=runtime.model,
        )
        await self._store.mark_running(run.id)
        try:
            result = await runtime.execute(agent=agent, input_payload=input_payload)
        except RuntimeExecutionError as exc:
            logger.info(
                "Agent runtime rejected execution",
                extra={"run_id": str(run.id), "error_code": exc.code},
            )
            return await self._store.fail(
                run.id,
                {"code": exc.code, "message": str(exc)},
                provider=exc.provider or runtime.provider,
                model=exc.model or runtime.model,
            )
        except Exception:
            logger.exception(
                "Agent runtime failed",
                extra={"run_id": str(run.id)},
            )
            return await self._store.fail(
                run.id,
                {
                    "code": "runtime_error",
                    "message": "The Agent runtime failed to complete the execution.",
                },
                provider=runtime.provider,
                model=runtime.model,
            )
        return await self._store.succeed(run.id, result)
