from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.domain.models import (
    Agent,
    AgentAction,
    AgentEvent,
    AgentRiskLevel,
    AgentStatus,
    AgentType,
)

_SLUG_PATTERN = r"^[a-z0-9]+(?:-[a-z0-9]+)*$"


class AgentCreateRequest(BaseModel):
    """Agent creation fields. Server owns id/tenant/status/revision/actors."""

    model_config = ConfigDict(extra="forbid")

    slug: str = Field(min_length=1, max_length=80, pattern=_SLUG_PATTERN)
    name: str = Field(min_length=1, max_length=160)
    description: str = Field(max_length=4000)
    agent_type: AgentType
    risk_level: AgentRiskLevel
    config: dict[str, Any]


class AgentUpdateRequest(BaseModel):
    """Mutable Agent fields only. Lifecycle state is changed by dedicated routes."""

    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=160)
    description: str | None = Field(default=None, max_length=4000)
    agent_type: AgentType | None = None
    risk_level: AgentRiskLevel | None = None
    config: dict[str, Any] | None = None


class LifecycleRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str | None = Field(default=None, max_length=1000)


class AgentResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: UUID
    slug: str
    name: str
    description: str
    agent_type: AgentType
    status: AgentStatus
    risk_level: AgentRiskLevel
    config: dict[str, Any]
    revision: int
    created_by: UUID
    updated_by: UUID
    created_at: datetime
    updated_at: datetime
    archived_at: datetime | None
    archived_by: UUID | None

    @classmethod
    def from_agent(cls, agent: Agent) -> AgentResponse:
        return cls(
            id=agent.id,
            slug=agent.slug,
            name=agent.name,
            description=agent.description,
            agent_type=agent.agent_type,
            status=agent.status,
            risk_level=agent.risk_level,
            config=agent.configuration,
            revision=agent.revision,
            created_by=agent.created_by,
            updated_by=agent.updated_by,
            created_at=agent.created_at,
            updated_at=agent.updated_at,
            archived_at=agent.archived_at,
            archived_by=agent.archived_by,
        )


class AgentListData(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[AgentResponse]
    next_cursor: str | None
    has_more: bool


class AgentEventResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: UUID
    agent_id: UUID
    actor_user_id: UUID
    action: AgentAction
    from_status: AgentStatus | None
    to_status: AgentStatus | None
    reason: str | None
    revision: int
    request_id: str
    occurred_at: datetime
    metadata: dict[str, Any]

    @classmethod
    def from_event(cls, event: AgentEvent) -> AgentEventResponse:
        return cls(
            id=event.id,
            agent_id=event.agent_id,
            actor_user_id=event.actor_user_id,
            action=event.action,
            from_status=event.from_status,
            to_status=event.to_status,
            reason=event.reason,
            revision=event.revision,
            request_id=event.request_id,
            occurred_at=event.occurred_at,
            metadata=event.event_metadata,
        )


class AgentEventListData(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[AgentEventResponse]
    next_cursor: str | None
    has_more: bool
