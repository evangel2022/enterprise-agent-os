from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from app.domain.models import Agent, AgentEvent, ExecutionRun


@dataclass(frozen=True, slots=True)
class AgentCursor:
    created_at: datetime
    id: UUID


@dataclass(frozen=True, slots=True)
class AgentPage:
    items: list[Agent]
    next_cursor: AgentCursor | None
    has_more: bool


@dataclass(frozen=True, slots=True)
class AgentEventCursor:
    occurred_at: datetime
    id: UUID


@dataclass(frozen=True, slots=True)
class AgentEventPage:
    items: list[AgentEvent]
    next_cursor: AgentEventCursor | None
    has_more: bool


@dataclass(frozen=True, slots=True)
class ExecutionRunCursor:
    created_at: datetime
    id: UUID


@dataclass(frozen=True, slots=True)
class ExecutionRunPage:
    items: list[ExecutionRun]
    next_cursor: ExecutionRunCursor | None
    has_more: bool
