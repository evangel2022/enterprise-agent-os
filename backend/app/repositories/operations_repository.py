from __future__ import annotations

from datetime import date, datetime
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

UNKNOWN_OUTCOME_CODE = "execution_interrupted_outcome_unknown"
BEFORE_DISPATCH_CODE = "execution_interrupted_before_dispatch"


class OperationsRepository:
    """Database-side tenant-scoped Operations aggregates."""

    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self._session = session
        self._tenant_id = tenant_id

    async def agent_status_counts(self) -> dict[str, int]:
        result = await self._session.execute(
            text(
                """
                SELECT status, count(*) AS count
                FROM public.agents
                WHERE tenant_id = :tenant_id
                GROUP BY status
                """
            ),
            {"tenant_id": self._tenant_id},
        )
        return {str(row.status): int(row.count) for row in result}

    async def run_status_counts(
        self,
        *,
        window_start: datetime,
        window_end: datetime,
    ) -> list[dict[str, object]]:
        result = await self._session.execute(
            text(
                """
                SELECT
                    status,
                    count(*) AS count,
                    count(*) FILTER (
                        WHERE status = 'failed'
                          AND error->>'code' = :unknown_code
                    ) AS unknown_outcome,
                    count(*) FILTER (
                        WHERE status = 'failed'
                          AND error->>'code' = :before_code
                    ) AS before_dispatch_interrupted
                FROM public.execution_runs
                WHERE tenant_id = :tenant_id
                  AND created_at >= :window_start
                  AND created_at < :window_end
                GROUP BY status
                """
            ),
            {
                "tenant_id": self._tenant_id,
                "window_start": window_start,
                "window_end": window_end,
                "unknown_code": UNKNOWN_OUTCOME_CODE,
                "before_code": BEFORE_DISPATCH_CODE,
            },
        )
        return [
            {
                "status": str(row.status),
                "count": int(row.count),
                "unknown_outcome": int(row.unknown_outcome),
                "before_dispatch_interrupted": int(row.before_dispatch_interrupted),
            }
            for row in result
        ]

    async def run_daily_counts(
        self,
        *,
        window_start: datetime,
        window_end: datetime,
    ) -> list[dict[str, object]]:
        result = await self._session.execute(
            text(
                """
                SELECT
                    (date_trunc('day', created_at AT TIME ZONE 'UTC'))::date AS bucket,
                    count(*) AS total,
                    count(*) FILTER (WHERE status = 'succeeded') AS succeeded,
                    count(*) FILTER (WHERE status = 'failed') AS failed,
                    count(*) FILTER (
                        WHERE status = 'failed'
                          AND error->>'code' = :unknown_code
                    ) AS unknown_outcome,
                    count(*) FILTER (
                        WHERE status = 'failed'
                          AND error->>'code' = :before_code
                    ) AS before_dispatch_interrupted
                FROM public.execution_runs
                WHERE tenant_id = :tenant_id
                  AND created_at >= :window_start
                  AND created_at < :window_end
                GROUP BY bucket
                ORDER BY bucket
                """
            ),
            {
                "tenant_id": self._tenant_id,
                "window_start": window_start,
                "window_end": window_end,
                "unknown_code": UNKNOWN_OUTCOME_CODE,
                "before_code": BEFORE_DISPATCH_CODE,
            },
        )
        return [
            {
                "date": (
                    row.bucket
                    if isinstance(row.bucket, date)
                    else date.fromisoformat(str(row.bucket))
                ),
                "total": int(row.total),
                "succeeded": int(row.succeeded),
                "failed": int(row.failed),
                "unknown_outcome": int(row.unknown_outcome),
                "before_dispatch_interrupted": int(row.before_dispatch_interrupted),
            }
            for row in result
        ]
