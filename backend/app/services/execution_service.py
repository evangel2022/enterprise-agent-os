from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import func, select, text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import AppSettings
from app.core.tenancy import TenantContext
from app.domain.models import Agent, AgentStatus, ExecutionRun, ExecutionStatus
from app.runtime.base import AgentRuntime, RuntimeExecutionError, RuntimeResult
from app.runtime.factory import build_runtime

logger = logging.getLogger(__name__)


class AgentNotActiveError(Exception):
    """The Agent was disabled/archived before the Run transaction."""


class IdempotencyConflictError(Exception):
    """An idempotency key was reused with a different Agent or input."""


class DispatchRejectedError(Exception):
    """The dispatch marker could not be claimed; Provider must not be called."""


class InvalidTransitionError(Exception):
    """A conditional Run transition lost its state race."""


@dataclass(frozen=True, slots=True)
class CreateRunResult:
    run: ExecutionRun
    created: bool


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

    async def _find_idempotent(
        self,
        session: AsyncSession,
        idempotency_key: str,
    ) -> ExecutionRun | None:
        result = await session.execute(
            select(ExecutionRun).where(
                ExecutionRun.tenant_id == self._tenant_id,
                ExecutionRun.actor_user_id == self._actor_user_id,
                ExecutionRun.idempotency_key == idempotency_key,
            )
        )
        return result.scalar_one_or_none()

    @staticmethod
    def _validate_idempotent(
        existing: ExecutionRun,
        *,
        agent: Agent,
        input_payload: dict[str, object],
    ) -> None:
        if existing.agent_id != agent.id or existing.input_payload != input_payload:
            raise IdempotencyConflictError(
                "Idempotency-Key was already used with a different Agent or input."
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
        idempotency_key: str | None = None,
    ) -> CreateRunResult:
        # A replay must not require the Agent to still be active. Validate the
        # existing Run before taking the Agent lock.
        if idempotency_key is not None:
            async with self._session_factory() as session:
                async with session.begin():
                    await self._set_context(session)
                    existing = await self._find_idempotent(session, idempotency_key)
                if existing is not None:
                    self._validate_idempotent(
                        existing,
                        agent=agent,
                        input_payload=input_payload,
                    )
                    return CreateRunResult(existing, created=False)

        try:
            async with self._session_factory() as session:
                async with session.begin():
                    await self._set_context(session)

                    if idempotency_key is not None:
                        existing = await self._find_idempotent(session, idempotency_key)
                        if existing is not None:
                            self._validate_idempotent(
                                existing,
                                agent=agent,
                                input_payload=input_payload,
                            )
                            return CreateRunResult(existing, created=False)

                    locked_agent = await session.execute(
                        select(Agent)
                        .where(
                            Agent.id == agent.id,
                            Agent.tenant_id == self._tenant_id,
                        )
                        .with_for_update()
                    )
                    current_agent = locked_agent.scalar_one_or_none()
                    if current_agent is None or current_agent.status is not AgentStatus.ACTIVE:
                        raise AgentNotActiveError(
                            "Only an active Agent can be executed."
                        )

                    run = ExecutionRun(
                        tenant_id=self._tenant_id,
                        agent_id=current_agent.id,
                        agent_revision=current_agent.revision,
                        actor_user_id=self._actor_user_id,
                        request_id=request_id,
                        trace_id=trace_id,
                        status=ExecutionStatus.QUEUED,
                        input_payload=input_payload,
                        provider=provider,
                        model=model,
                        idempotency_key=idempotency_key,
                    )
                    session.add(run)
                    await session.flush()
                    await session.refresh(run)
                return CreateRunResult(run, created=True)
        except IntegrityError as exc:
            if idempotency_key is None:
                raise
            # The partial unique index is the final concurrency guard. The
            # writer that lost the race reads and validates the winning Run.
            async with self._session_factory() as session:
                async with session.begin():
                    await self._set_context(session)
                    existing = await self._find_idempotent(session, idempotency_key)
                    if existing is None:
                        raise RuntimeError(
                            "Idempotency conflict without a visible existing Run."
                        ) from exc
                    self._validate_idempotent(
                        existing,
                        agent=agent,
                        input_payload=input_payload,
                    )
                    return CreateRunResult(existing, created=False)

    async def mark_running(self, run_id: UUID) -> None:
        async with self._session_factory() as session:
            async with session.begin():
                await self._set_context(session)
                result = await session.execute(
                    update(ExecutionRun)
                    .where(
                        ExecutionRun.id == run_id,
                        ExecutionRun.tenant_id == self._tenant_id,
                        ExecutionRun.status == ExecutionStatus.QUEUED,
                    )
                    .values(
                        status=ExecutionStatus.RUNNING,
                        started_at=datetime.now(UTC),
                    )
                    .returning(ExecutionRun.id)
                )
                if result.scalar_one_or_none() is None:
                    raise InvalidTransitionError(
                        "Execution run could not transition from queued to running."
                    )

    async def mark_dispatched(self, run_id: UUID) -> bool:
        async with self._session_factory() as session:
            async with session.begin():
                await self._set_context(session)
                result = await session.execute(
                    update(ExecutionRun)
                    .where(
                        ExecutionRun.id == run_id,
                        ExecutionRun.tenant_id == self._tenant_id,
                        ExecutionRun.status == ExecutionStatus.RUNNING,
                        ExecutionRun.provider_dispatched_at.is_(None),
                    )
                    .values(provider_dispatched_at=datetime.now(UTC))
                    .returning(ExecutionRun.id)
                )
                return result.scalar_one_or_none() is not None

    async def succeed(self, run_id: UUID, result: RuntimeResult) -> ExecutionRun:
        async with self._session_factory() as session:
            async with session.begin():
                await self._set_context(session)
                updated = await session.execute(
                    update(ExecutionRun)
                    .where(
                        ExecutionRun.id == run_id,
                        ExecutionRun.tenant_id == self._tenant_id,
                        ExecutionRun.status == ExecutionStatus.RUNNING,
                    )
                    .values(
                        status=ExecutionStatus.SUCCEEDED,
                        output_payload=result.output,
                        provider=result.provider,
                        model=result.model,
                        provider_request_id=result.provider_request_id,
                        prompt_tokens=result.prompt_tokens,
                        completion_tokens=result.completion_tokens,
                        total_tokens=result.total_tokens,
                        latency_ms=result.latency_ms,
                        completed_at=datetime.now(UTC),
                    )
                    .returning(ExecutionRun)
                )
                run = updated.scalar_one_or_none()
                if run is None:
                    raise InvalidTransitionError(
                        "Execution run could not transition from running to succeeded."
                    )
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
                now = datetime.now(UTC)
                updated = await session.execute(
                    update(ExecutionRun)
                    .where(
                        ExecutionRun.id == run_id,
                        ExecutionRun.tenant_id == self._tenant_id,
                        ExecutionRun.status.in_(
                            (ExecutionStatus.QUEUED, ExecutionStatus.RUNNING)
                        ),
                    )
                    .values(
                        status=ExecutionStatus.FAILED,
                        error=error,
                        provider=provider,
                        model=model,
                        started_at=func.coalesce(ExecutionRun.started_at, now),
                        completed_at=now,
                    )
                    .returning(ExecutionRun)
                )
                run = updated.scalar_one_or_none()
                if run is None:
                    raise InvalidTransitionError("Execution run is already terminal.")
                return run


class ExecutionService:
    """Validate and execute one Agent run with reliability boundaries."""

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
        idempotency_key: str | None = None,
    ) -> ExecutionRun:
        trace_id = uuid4()
        runtime = self._runtime or build_runtime(agent, self._settings)
        created = await self._store.create(
            agent=agent,
            request_id=self._request_id,
            trace_id=trace_id,
            input_payload=input_payload,
            provider=runtime.provider,
            model=runtime.model,
            idempotency_key=idempotency_key,
        )
        if not created.created:
            return created.run

        run = created.run
        await self._store.mark_running(run.id)
        if not await self._store.mark_dispatched(run.id):
            raise DispatchRejectedError(
                "Execution run was not dispatchable; Provider was not called."
            )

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
