from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Literal

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.tenancy import TenantContext
from app.repositories.operations_repository import OperationsRepository

SummaryWindow = Literal["7d", "30d"]
_AGENT_STATUSES = ("draft", "active", "disabled", "archived")
_WINDOW_DAYS: dict[SummaryWindow, int] = {"7d": 7, "30d": 30}


class OperationsSummaryService:
    def __init__(
        self,
        session: AsyncSession,
        context: TenantContext,
        *,
        now: datetime | None = None,
    ) -> None:
        self._repository = OperationsRepository(session, context.tenant_id)
        self._now = now or datetime.now(UTC)
        if self._now.tzinfo is None:
            raise ValueError("Operations summary time must be timezone-aware")

    async def summary(self, window: SummaryWindow) -> dict[str, object]:
        window_start = self._now - timedelta(days=_WINDOW_DAYS[window])
        window_end = self._now
        agent_counts = await self._repository.agent_status_counts()
        run_rows = await self._repository.run_status_counts(
            window_start=window_start,
            window_end=window_end,
        )
        trend_rows = await self._repository.run_daily_counts(
            window_start=window_start,
            window_end=window_end,
        )

        agents = {status: int(agent_counts.get(status, 0)) for status in _AGENT_STATUSES}
        agents["total"] = sum(agents.values())

        run_status = {
            "queued": 0,
            "running": 0,
            "succeeded": 0,
            "failed": 0,
        }
        unknown_outcome = 0
        before_dispatch = 0
        for row in run_rows:
            status = str(row["status"])
            if status in run_status:
                run_status[status] += int(row["count"])
            unknown_outcome += int(row["unknown_outcome"])
            before_dispatch += int(row["before_dispatch_interrupted"])

        failed = run_status["failed"]
        other_failed = max(0, failed - unknown_outcome - before_dispatch)
        terminal_total = run_status["succeeded"] + failed
        runs = {
            "total": sum(run_status.values()),
            **run_status,
            "unknown_outcome": unknown_outcome,
            "before_dispatch_interrupted": before_dispatch,
            "other_failed": other_failed,
            "terminal_total": terminal_total,
            "success_rate": (
                run_status["succeeded"] / terminal_total if terminal_total else None
            ),
            "failure_rate": failed / terminal_total if terminal_total else None,
            "rate_denominator": "succeeded + failed",
        }

        buckets = {
            row["date"]: {
                "date": row["date"],
                "total": int(row["total"]),
                "succeeded": int(row["succeeded"]),
                "failed": int(row["failed"]),
                "unknown_outcome": int(row["unknown_outcome"]),
                "before_dispatch_interrupted": int(row["before_dispatch_interrupted"]),
            }
            for row in trend_rows
        }
        first_day = window_start.date()
        last_day = (window_end - timedelta(microseconds=1)).date()
        trend: list[dict[str, object]] = []
        current = first_day
        while current <= last_day:
            trend.append(
                buckets.get(
                    current,
                    {
                        "date": current,
                        "total": 0,
                        "succeeded": 0,
                        "failed": 0,
                        "unknown_outcome": 0,
                        "before_dispatch_interrupted": 0,
                    },
                )
            )
            current += timedelta(days=1)

        return {
            "generated_at": self._now,
            "window": window,
            "window_start": window_start,
            "window_end": window_end,
            "agents": agents,
            "runs": runs,
            "trend": trend,
        }
