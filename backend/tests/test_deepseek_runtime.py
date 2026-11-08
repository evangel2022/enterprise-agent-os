from __future__ import annotations

import json
import uuid
from typing import Any

import httpx
import pytest

from app.core.config import AppSettings
from app.domain.models import Agent, AgentStatus
from app.runtime.base import RuntimeExecutionError
from app.runtime.deepseek import DeepSeekRuntime


def _agent() -> Agent:
    return Agent(
        id=uuid.UUID("11111111-1111-4111-8111-111111111111"),
        tenant_id=uuid.UUID("22222222-2222-4222-8222-222222222222"),
        slug="deepseek-test",
        name="DeepSeek Test",
        description="A DeepSeek runtime test Agent.",
        agent_type="assistant",
        status=AgentStatus.ACTIVE,
        risk_level="low",
        revision=5,
        created_by=uuid.UUID("33333333-3333-4333-8333-333333333333"),
        updated_by=uuid.UUID("33333333-3333-4333-8333-333333333333"),
    )


def _runtime(
    transport: httpx.AsyncBaseTransport,
    *,
    api_key: str | None = "test-key",
) -> DeepSeekRuntime:
    settings = AppSettings(
        deepseek_api_key=api_key,
        deepseek_base_url="https://api.deepseek.com",
        deepseek_model="deepseek-flash",
        deepseek_timeout_seconds=5,
    )
    return DeepSeekRuntime(
        settings=settings,
        model="deepseek-flash",
        system_prompt="You are an EAOS assistant.",
        temperature=0.7,
        max_tokens=2048,
        transport=transport,
    )


def _success_response(request: httpx.Request) -> httpx.Response:
    return httpx.Response(
        200,
        headers={"x-request-id": "provider-request-1"},
        json={
            "id": "chatcmpl-1",
            "model": "deepseek-flash",
            "choices": [
                {
                    "finish_reason": "stop",
                    "message": {
                        "content": "EAOS response.",
                        "reasoning_content": "hidden reasoning",
                    },
                }
            ],
            "usage": {
                "prompt_tokens": 10,
                "completion_tokens": 4,
                "total_tokens": 14,
            },
        },
    )


@pytest.mark.asyncio
async def test_deepseek_request_shape_and_success_parsing() -> None:
    captured: dict[str, Any] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["headers"] = request.headers
        captured["body"] = json.loads(request.content)
        return _success_response(request)

    runtime = _runtime(httpx.MockTransport(handler))
    result = await runtime.execute(
        agent=_agent(),
        input_payload={"message": "Hello DeepSeek"},
    )

    assert captured["body"] == {
        "model": "deepseek-flash",
        "messages": [
            {"role": "system", "content": "You are an EAOS assistant."},
            {"role": "user", "content": "Hello DeepSeek"},
        ],
        "stream": False,
        "thinking": {"type": "disabled"},
        "temperature": 0.7,
        "max_tokens": 2048,
    }
    assert captured["headers"]["Authorization"] == "Bearer test-key"
    assert result.provider == "deepseek"
    assert result.model == "deepseek-flash"
    assert result.output["content"] == "EAOS response."
    assert "reasoning_content" not in result.output
    assert result.provider_request_id == "provider-request-1"
    assert result.prompt_tokens == 10
    assert result.completion_tokens == 4
    assert result.total_tokens == 14
    assert result.latency_ms >= 0


@pytest.mark.asyncio
async def test_deepseek_missing_key_does_not_attempt_http() -> None:
    called = False

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal called
        called = True
        return _success_response(request)

    runtime = _runtime(httpx.MockTransport(handler), api_key=None)

    with pytest.raises(RuntimeExecutionError) as exc_info:
        await runtime.execute(agent=_agent(), input_payload={"message": "Hello"})

    assert exc_info.value.code == "provider_not_configured"
    assert called is False
    assert "test-key" not in str(exc_info.value)


@pytest.mark.parametrize(
    ("status", "code"),
    [
        (400, "provider_bad_request"),
        (401, "provider_authentication_failed"),
        (402, "provider_billing_error"),
        (429, "provider_rate_limited"),
        (503, "provider_unavailable"),
    ],
)
@pytest.mark.asyncio
async def test_deepseek_status_mapping(status: int, code: str) -> None:
    runtime = _runtime(
        httpx.MockTransport(
            lambda request: httpx.Response(status, json={"error": {"message": "provider"}})
        )
    )

    with pytest.raises(RuntimeExecutionError) as exc_info:
        await runtime.execute(agent=_agent(), input_payload={"message": "Hello"})

    assert exc_info.value.code == code
    assert "test-key" not in str(exc_info.value)


@pytest.mark.asyncio
async def test_deepseek_timeout_and_empty_and_incomplete_responses() -> None:
    def timeout_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.TimeoutException("timeout")

    timeout_runtime = _runtime(httpx.MockTransport(timeout_handler))
    with pytest.raises(RuntimeExecutionError) as timeout_exc:
        await timeout_runtime.execute(agent=_agent(), input_payload={"message": "Hello"})
    assert timeout_exc.value.code == "provider_timeout"

    empty_runtime = _runtime(
        httpx.MockTransport(
            lambda request: httpx.Response(
                200,
                json={
                    "choices": [
                        {
                            "finish_reason": "stop",
                            "message": {"content": "   "},
                        }
                    ]
                },
            )
        )
    )
    with pytest.raises(RuntimeExecutionError) as empty_exc:
        await empty_runtime.execute(agent=_agent(), input_payload={"message": "Hello"})
    assert empty_exc.value.code == "provider_empty_response"

    incomplete_runtime = _runtime(
        httpx.MockTransport(
            lambda request: httpx.Response(
                200,
                json={
                    "choices": [
                        {
                            "finish_reason": "length",
                            "message": {"content": "partial"},
                        }
                    ]
                },
            )
        )
    )
    with pytest.raises(RuntimeExecutionError) as incomplete_exc:
        await incomplete_runtime.execute(agent=_agent(), input_payload={"message": "Hello"})
    assert incomplete_exc.value.code == "provider_incomplete_response"
