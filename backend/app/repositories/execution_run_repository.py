from __future__ import annotations

from uuid import UUID

from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.models import ExecutionRun, ExecutionStatus
from app.domain.pagination import ExecutionRunCursor


class ExecutionRunRepository:
    """Tenant-scoped execution-run reads using the caller's RLS session."""

    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self._session = session
        self._tenant_id = tenant_id

    async def get_by_id(self, run_id: UUID) -> ExecutionRun | None:
        result = await self._session.execute(
            select(ExecutionRun).where(
                ExecutionRun.id == run_id,
                ExecutionRun.tenant_id == self._tenant_id,
            )
        )
        return result.scalar_one_or_none()

    async def list_page(
        self,
        *,
        agent_id: UUID | None = None,
        status: ExecutionStatus | None = None,
        limit: int,
        cursor: ExecutionRunCursor | None = None,
    ) -> tuple[list[ExecutionRun], ExecutionRunCursor | None, bool]:
        if limit < 1:
            raise ValueError("limit must be positive")
        statement = select(ExecutionRun).where(
            ExecutionRun.tenant_id == self._tenant_id,
        )
        if agent_id is not None:
            statement = statement.where(ExecutionRun.agent_id == agent_id)
        if status is not None:
            statement = statement.where(ExecutionRun.status == status)
        if cursor is not None:
            statement = statement.where(
                or_(
                    ExecutionRun.created_at < cursor.created_at,
                    and_(
                        ExecutionRun.created_at == cursor.created_at,
                        ExecutionRun.id < cursor.id,
                    ),
                )
            )
        statement = statement.order_by(
            ExecutionRun.created_at.desc(),
            ExecutionRun.id.desc(),
        ).limit(limit + 1)
        result = await self._session.execute(statement)
        rows = list(result.scalars().all())
        has_more = len(rows) > limit
        items = rows[:limit]
        next_cursor = (
            ExecutionRunCursor(created_at=items[-1].created_at, id=items[-1].id)
            if has_more and items
            else None
        )
        return items, next_cursor, has_more
