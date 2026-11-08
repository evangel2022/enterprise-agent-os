from __future__ import annotations

import uuid

import pytest
from pydantic import ValidationError

from app.domain.models import Agent, AgentStatus
from app.runtime.base import RuntimeExecutionError
from app.runtime.deterministic import DeterministicEchoRuntime
from app.schemas.execution_runs import ExecutionRunRequest


def _agent() -> Agent:
    return Agent(
        id=uuid.UUID("11111111-1111-4111-8111-111111111111"),
        tenant_id=uuid.UUID("22222222-2222-4222-8222-222222222222"),
        slug="runtime-test",
        name="Runtime Test",
        description="A deterministic runtime test Agent.",
        agent_type="assistant",
        status=AgentStatus.ACTIVE,
        risk_level="low",
        revision=4,
        created_by=uuid.UUID("33333333-3333-4333-8333-333333333333"),
        updated_by=uuid.UUID("33333333-3333-4333-8333-333333333333"),
    )


@pytest.mark.asyncio
async def test_deterministic_echo_is_stable_and_does_not_call_external_services() -> None:
    runtime = DeterministicEchoRuntime()

    first = await runtime.execute(agent=_agent(), input_payload={"message": "Hello EAOS"})
    second = await runtime.execute(agent=_agent(), input_payload={"message": "Hello EAOS"})

    assert first.output == second.output
    assert first.output == {
        "runtime": "deterministic-echo",
        "message": "Hello EAOS",
        "agent_id": "11111111-1111-4111-8111-111111111111",
        "agent_revision": 4,
        "result": "Execution completed successfully",
    }
    assert first.provider == "deterministic"
    assert first.model == "deterministic-echo"
    assert first.total_tokens is None


@pytest.mark.asyncio
async def test_runtime_rejects_non_string_message() -> None:
    runtime = DeterministicEchoRuntime()

    with pytest.raises(RuntimeExecutionError, match="message must be a string"):
        await runtime.execute(agent=_agent(), input_payload={"message": 42})


def test_execution_request_rejects_non_object_input() -> None:
    with pytest.raises(ValidationError):
        ExecutionRunRequest(input=["not", "an", "object"])  # type: ignore[arg-type]


def test_execution_request_defaults_to_empty_object() -> None:
    request = ExecutionRunRequest()
    assert request.input == {}
