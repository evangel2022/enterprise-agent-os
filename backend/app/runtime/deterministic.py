from __future__ import annotations

import time
from typing import Any

from app.domain.models import Agent
from app.runtime.base import RuntimeExecutionError, RuntimeResult


class DeterministicEchoRuntime:
    """Local deterministic runtime retained for tests and development."""

    provider = "deterministic"
    model = "deterministic-echo"

    async def execute(
        self,
        *,
        agent: Agent,
        input_payload: dict[str, Any],
    ) -> RuntimeResult:
        started = time.perf_counter()
        message = input_payload.get("message", "")
        if not isinstance(message, str):
            raise RuntimeExecutionError(
                "input.message must be a string when supplied.",
                code="invalid_runtime_input",
                provider=self.provider,
                model=self.model,
            )
        output = {
            "runtime": "deterministic-echo",
            "message": message,
            "agent_id": str(agent.id),
            "agent_revision": agent.revision,
            "result": "Execution completed successfully",
        }
        return RuntimeResult(
            output=output,
            provider=self.provider,
            model=self.model,
            provider_request_id=None,
            prompt_tokens=None,
            completion_tokens=None,
            total_tokens=None,
            latency_ms=max(0, int((time.perf_counter() - started) * 1000)),
        )
