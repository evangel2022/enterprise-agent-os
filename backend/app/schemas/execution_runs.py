from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.domain.models import ExecutionRun, ExecutionStatus


class ExecutionRunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    input: dict[str, Any] = Field(default_factory=dict)


class ExecutionRunError(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str = Field(min_length=1, max_length=64)
    message: str = Field(min_length=1, max_length=2000)


class ExecutionRunResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: UUID
    tenant_id: UUID
    agent_id: UUID
    agent_revision: int
    actor_user_id: UUID
    request_id: str
    trace_id: UUID
    status: ExecutionStatus
    input: dict[str, Any]
    output: dict[str, Any] | None
    error: ExecutionRunError | None
    provider: str | None
    model: str | None
    provider_request_id: str | None
    prompt_tokens: int | None
    completion_tokens: int | None
    total_tokens: int | None
    latency_ms: int | None
    created_at: datetime
    started_at: datetime | None
    completed_at: datetime | None

    @classmethod
    def from_run(cls, run: ExecutionRun) -> ExecutionRunResponse:
        error = None
        if run.error is not None:
            error = ExecutionRunError(
                code=str(run.error.get("code", "runtime_error")),
                message=str(run.error.get("message", "Agent execution failed.")),
            )
        return cls(
            id=run.id,
            tenant_id=run.tenant_id,
            agent_id=run.agent_id,
            agent_revision=run.agent_revision,
            actor_user_id=run.actor_user_id,
            request_id=run.request_id,
            trace_id=run.trace_id,
            status=run.status,
            input=run.input_payload,
            output=run.output_payload,
            error=error,
            provider=run.provider,
            model=run.model,
            provider_request_id=run.provider_request_id,
            prompt_tokens=run.prompt_tokens,
            completion_tokens=run.completion_tokens,
            total_tokens=run.total_tokens,
            latency_ms=run.latency_ms,
            created_at=run.created_at,
            started_at=run.started_at,
            completed_at=run.completed_at,
        )


class ExecutionRunListData(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[ExecutionRunResponse]
    next_cursor: str | None
    has_more: bool
