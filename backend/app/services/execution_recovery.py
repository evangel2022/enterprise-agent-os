from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class RecoveryStats:
    queued_recovered: int
    running_before_dispatch: int
    outcome_unknown: int

    @property
    def total(self) -> int:
        return self.queued_recovered + self.running_before_dispatch + self.outcome_unknown


class ExecutionRecoveryService:
    """Call the fixed-cutoff recovery maintenance function.

    This service is used by the dedicated worker identity. It must never be
    wired to the API session factory: eaos_app has no EXECUTE privilege and no
    membership in eaos_recovery.
    """

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    async def recover_once(self) -> RecoveryStats:
        async with self._session_factory() as session:
            async with session.begin():
                result = await session.execute(
                    text(
                        "SELECT queued_recovered, running_before_dispatch, outcome_unknown "
                        "FROM public.recover_stale_execution_runs()"
                    )
                )
                row = result.one()

        stats = RecoveryStats(
            queued_recovered=int(row[0]),
            running_before_dispatch=int(row[1]),
            outcome_unknown=int(row[2]),
        )
        if stats.total:
            logger.info(
                "Execution recovery completed",
                extra={
                    "queued_recovered": stats.queued_recovered,
                    "running_before_dispatch": stats.running_before_dispatch,
                    "outcome_unknown": stats.outcome_unknown,
                },
            )
        return stats


async def run_execution_recovery_loop(
    session_factory: async_sessionmaker[AsyncSession],
    interval_seconds: int,
) -> None:
    """Run at worker start, then every interval; cancellation is expected."""

    service = ExecutionRecoveryService(session_factory)
    while True:
        try:
            await service.recover_once()
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Execution recovery pass failed")
        await asyncio.sleep(interval_seconds)
