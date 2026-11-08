from __future__ import annotations

import json
from uuid import UUID, uuid4

from sqlalchemy import and_, or_, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.models import AgentEvent
from app.domain.pagination import AgentEventCursor


class AgentEventRepository:
    """Tenant-scoped append-only AgentEvent persistence."""

    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self._session = session
        self._tenant_id = tenant_id

    @property
    def _dialect_name(self) -> str:
        bind = self._session.bind
        return bind.dialect.name if bind is not None else ""

    async def add(self, event: AgentEvent) -> AgentEvent:
        # PostgreSQL owns id/occurred_at and the runtime role cannot INSERT
        # those columns. SQLite unit tests get an explicit UUID only.
        columns = [
            "tenant_id",
            "agent_id",
            "actor_user_id",
            "action",
            "from_status",
            "to_status",
            "reason",
            "revision",
            "request_id",
            "metadata",
        ]
        params: dict[str, object] = {
            "tenant_id": event.tenant_id,
            "agent_id": event.agent_id,
            "actor_user_id": event.actor_user_id,
            "action": event.action.value,
            "from_status": event.from_status.value if event.from_status else None,
            "to_status": event.to_status.value if event.to_status else None,
            "reason": event.reason,
            "revision": event.revision,
            "request_id": event.request_id,
            "metadata": json.dumps(event.event_metadata),
        }
        if self._dialect_name == "sqlite":
            columns.insert(0, "id")
            params["id"] = (event.id or uuid4()).hex
            for column in ("tenant_id", "agent_id", "actor_user_id"):
                params[column] = params[column].hex
        column_sql = ", ".join(columns)
        value_sql = ", ".join(f":{column}" for column in columns)
        if self._dialect_name == "postgresql":
            value_sql = value_sql.replace(
                ":metadata",
                "CAST(:metadata AS jsonb)",
            )
        result = await self._session.execute(
            text(f"INSERT INTO agent_events ({column_sql}) VALUES ({value_sql}) RETURNING id"),
            params,
        )
        event_id = result.scalar_one()
        event.id = event_id if isinstance(event_id, UUID) else UUID(str(event_id))
        return event

    async def list_for_agent_page(
        self,
        agent_id: UUID,
        *,
        limit: int,
        cursor: AgentEventCursor | None = None,
    ) -> tuple[list[AgentEvent], AgentEventCursor | None, bool]:
        if limit < 1:
            raise ValueError("limit must be positive")
        statement = select(AgentEvent).where(
            AgentEvent.tenant_id == self._tenant_id,
            AgentEvent.agent_id == agent_id,
        )
        if cursor is not None:
            statement = statement.where(
                or_(
                    AgentEvent.occurred_at < cursor.occurred_at,
                    and_(
                        AgentEvent.occurred_at == cursor.occurred_at,
                        AgentEvent.id < cursor.id,
                    ),
                )
            )
        statement = statement.order_by(AgentEvent.occurred_at.desc(), AgentEvent.id.desc()).limit(
            limit + 1
        )
        result = await self._session.execute(statement)
        rows = list(result.scalars().all())
        has_more = len(rows) > limit
        items = rows[:limit]
        next_cursor = (
            AgentEventCursor(
                occurred_at=items[-1].occurred_at,
                id=items[-1].id,
            )
            if has_more and items
            else None
        )
        return items, next_cursor, has_more

    async def list_for_agent(self, agent_id: UUID) -> list[AgentEvent]:
        result = await self._session.execute(
            select(AgentEvent)
            .where(
                AgentEvent.tenant_id == self._tenant_id,
                AgentEvent.agent_id == agent_id,
            )
            .order_by(AgentEvent.revision, AgentEvent.occurred_at, AgentEvent.id)
        )
        return list(result.scalars().all())
