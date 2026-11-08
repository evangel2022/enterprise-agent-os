from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol

from app.domain.models import Agent


@dataclass(frozen=True, slots=True)
class RuntimeResult:
    output: dict[str, Any]
    provider: str
    model: str
    provider_request_id: str | None
    prompt_tokens: int | None
    completion_tokens: int | None
    total_tokens: int | None
    latency_ms: int


class RuntimeExecutionError(Exception):
    """A provider/runtime failure safe to persist as a failed run."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "runtime_error",
        provider: str | None = None,
        model: str | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.provider = provider
        self.model = model


class AgentRuntime(Protocol):
    provider: str
    model: str

    async def execute(
        self,
        *,
        agent: Agent,
        input_payload: dict[str, Any],
    ) -> RuntimeResult: ...
