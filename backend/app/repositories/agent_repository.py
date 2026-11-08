from __future__ import annotations

import json
from collections.abc import Mapping
from uuid import UUID, uuid4

from sqlalchemy import and_, func, or_, select, text, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.models import Agent, AgentRiskLevel, AgentStatus, AgentType
from app.domain.pagination import AgentCursor


class AgentRepository:
    """Tenant-scoped Agent persistence using the caller's transaction.

    The repository never commits, creates a second transaction, or accepts a
    caller-selected tenant outside this tenant scope. PostgreSQL RLS remains the
    database enforcement boundary.
    """

    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self._session = session
        self._tenant_id = tenant_id

    @property
    def _dialect_name(self) -> str:
        bind = self._session.bind
        return bind.dialect.name if bind is not None else ""

    async def get_by_id(self, agent_id: UUID) -> Agent | None:
        result = await self._session.execute(
            select(Agent).where(
                Agent.id == agent_id,
                Agent.tenant_id == self._tenant_id,
            )
        )
        return result.scalar_one_or_none()

    async def get_by_slug(self, slug: str) -> Agent | None:
        result = await self._session.execute(
            select(Agent).where(
                Agent.slug == slug,
                Agent.tenant_id == self._tenant_id,
            )
        )
        return result.scalar_one_or_none()

    async def list(
        self,
        *,
        status: AgentStatus | None = None,
        agent_type: AgentType | None = None,
        risk_level: AgentRiskLevel | None = None,
    ) -> list[Agent]:
        statement = select(Agent).where(Agent.tenant_id == self._tenant_id)
        if status is not None:
            statement = statement.where(Agent.status == status)
        if agent_type is not None:
            statement = statement.where(Agent.agent_type == agent_type)
        if risk_level is not None:
            statement = statement.where(Agent.risk_level == risk_level)
        statement = statement.order_by(Agent.updated_at.desc(), Agent.id)
        result = await self._session.execute(statement)
        return list(result.scalars().all())

    async def list_page(
        self,
        *,
        limit: int,
        cursor: AgentCursor | None = None,
        status: AgentStatus | None = None,
        agent_type: AgentType | None = None,
        risk_level: AgentRiskLevel | None = None,
    ) -> tuple[list[Agent], AgentCursor | None, bool]:
        if limit < 1:
            raise ValueError("limit must be positive")
        statement = select(Agent).where(Agent.tenant_id == self._tenant_id)
        if status is not None:
            statement = statement.where(Agent.status == status)
        if agent_type is not None:
            statement = statement.where(Agent.agent_type == agent_type)
        if risk_level is not None:
            statement = statement.where(Agent.risk_level == risk_level)
        if cursor is not None:
            statement = statement.where(
                or_(
                    Agent.created_at < cursor.created_at,
                    and_(
                        Agent.created_at == cursor.created_at,
                        Agent.id < cursor.id,
                    ),
                )
            )
        statement = statement.order_by(Agent.created_at.desc(), Agent.id.desc()).limit(limit + 1)
        result = await self._session.execute(statement)
        rows = list(result.scalars().all())
        has_more = len(rows) > limit
        items = rows[:limit]
        next_cursor = (
            AgentCursor(created_at=items[-1].created_at, id=items[-1].id)
            if has_more and items
            else None
        )
        return items, next_cursor, has_more

    async def add(self, agent: Agent) -> Agent:
        # PostgreSQL grants INSERT only on these 11 columns and owns the UUID
        # default. SQLite unit tests have no UUID default, so they insert an
        # explicit Python UUID through the same parameterized statement.
        columns = [
            "tenant_id",
            "slug",
            "name",
            "description",
            "agent_type",
            "status",
            "risk_level",
            "configuration",
            "revision",
            "created_by",
            "updated_by",
        ]
        params: dict[str, object] = {
            "tenant_id": agent.tenant_id,
            "slug": agent.slug,
            "name": agent.name,
            "description": agent.description,
            "agent_type": agent.agent_type.value,
            "status": agent.status.value,
            "risk_level": agent.risk_level.value,
            "configuration": json.dumps(agent.configuration),
            "revision": agent.revision,
            "created_by": agent.created_by,
            "updated_by": agent.updated_by,
        }
        if self._dialect_name == "sqlite":
            columns.insert(0, "id")
            params["id"] = (agent.id or uuid4()).hex
            for column in ("tenant_id", "created_by", "updated_by"):
                params[column] = params[column].hex

        column_sql = ", ".join(columns)
        value_sql = ", ".join(f":{column}" for column in columns)
        if self._dialect_name == "postgresql":
            value_sql = value_sql.replace(
                ":configuration",
                "CAST(:configuration AS jsonb)",
            )
        result = await self._session.execute(
            text(f"INSERT INTO agents ({column_sql}) VALUES ({value_sql}) RETURNING id"),
            params,
        )
        agent_id = result.scalar_one()
        if not isinstance(agent_id, UUID):
            agent_id = UUID(str(agent_id))
        fresh = await self._session.execute(
            select(Agent)
            .where(
                Agent.id == agent_id,
                Agent.tenant_id == self._tenant_id,
            )
            .execution_options(populate_existing=True)
        )
        return fresh.scalar_one()

    async def update_fields(
        self,
        *,
        agent_id: UUID,
        expected_revision: int,
        values: Mapping[str, object],
    ) -> Agent | None:
        if not values:
            raise ValueError("update_fields requires at least one mutable field")
        if "revision" in values or "updated_at" in values:
            raise ValueError("revision and updated_at are managed by the repository")

        statement = (
            update(Agent)
            .where(
                Agent.id == agent_id,
                Agent.tenant_id == self._tenant_id,
                Agent.revision == expected_revision,
            )
            .values(
                **dict(values),
                revision=Agent.revision + 1,
                updated_at=func.now(),
            )
            .returning(Agent.id, Agent.revision)
        )
        result = await self._session.execute(statement)
        row = result.one_or_none()
        if row is None:
            return None

        fresh = await self._session.execute(
            select(Agent)
            .where(
                Agent.id == agent_id,
                Agent.tenant_id == self._tenant_id,
            )
            .execution_options(populate_existing=True)
        )
        return fresh.scalar_one_or_none()
