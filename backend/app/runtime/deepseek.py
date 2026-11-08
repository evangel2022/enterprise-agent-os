from __future__ import annotations

import time
from typing import Any

import httpx

from app.core.config import AppSettings
from app.domain.models import Agent
from app.runtime.base import RuntimeExecutionError, RuntimeResult


class DeepSeekRuntime:
    """OpenAI-compatible DeepSeek Chat Completions runtime.

    This adapter owns only the provider call. Tenant, Agent, RBAC, run
    persistence, and lifecycle checks remain outside the runtime.
    """

    provider = "deepseek"

    def __init__(
        self,
        *,
        settings: AppSettings,
        model: str,
        system_prompt: str,
        temperature: float,
        max_tokens: int,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._settings = settings
        self.model = model
        self._system_prompt = system_prompt
        self._temperature = temperature
        self._max_tokens = max_tokens
        self._transport = transport

    async def execute(
        self,
        *,
        agent: Agent,
        input_payload: dict[str, Any],
    ) -> RuntimeResult:
        message = input_payload.get("message")
        if not isinstance(message, str) or not message.strip():
            raise RuntimeExecutionError(
                "input.message must be a non-empty string.",
                code="provider_bad_request",
                provider=self.provider,
                model=self.model,
            )

        api_key = (
            self._settings.deepseek_api_key.get_secret_value()
            if self._settings.deepseek_api_key is not None
            else ""
        )
        if not api_key:
            raise RuntimeExecutionError(
                "DeepSeek is not configured: DEEPSEEK_API_KEY is missing.",
                code="provider_not_configured",
                provider=self.provider,
                model=self.model,
            )

        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": self._system_prompt},
                {"role": "user", "content": message},
            ],
            "stream": False,
            "thinking": {"type": "disabled"},
            "temperature": self._temperature,
            "max_tokens": self._max_tokens,
        }
        endpoint = f"{self._settings.deepseek_base_url.rstrip('/')}/chat/completions"
        started = time.perf_counter()

        try:
            async with httpx.AsyncClient(
                timeout=self._settings.deepseek_timeout_seconds,
                transport=self._transport,
            ) as client:
                response = await client.post(
                    endpoint,
                    headers={
                        "Authorization": f"Bearer {api_key}",
                        "Content-Type": "application/json",
                    },
                    json=payload,
                )
        except httpx.TimeoutException as exc:
            raise RuntimeExecutionError(
                "DeepSeek request timed out.",
                code="provider_timeout",
                provider=self.provider,
                model=self.model,
            ) from exc
        except httpx.HTTPError as exc:
            raise RuntimeExecutionError(
                "DeepSeek connection failed.",
                code="provider_connection_error",
                provider=self.provider,
                model=self.model,
            ) from exc

        latency_ms = max(0, int((time.perf_counter() - started) * 1000))
        if response.status_code != 200:
            code = {
                400: "provider_bad_request",
                401: "provider_authentication_failed",
                402: "provider_billing_error",
                429: "provider_rate_limited",
            }.get(response.status_code, "provider_unavailable")
            raise RuntimeExecutionError(
                f"DeepSeek returned HTTP {response.status_code}.",
                code=code,
                provider=self.provider,
                model=self.model,
            )

        try:
            body = response.json()
        except ValueError as exc:
            raise RuntimeExecutionError(
                "DeepSeek returned an invalid JSON response.",
                code="provider_invalid_response",
                provider=self.provider,
                model=self.model,
            ) from exc

        if not isinstance(body, dict):
            raise RuntimeExecutionError(
                "DeepSeek returned an invalid response.",
                code="provider_invalid_response",
                provider=self.provider,
                model=self.model,
            )
        choices = body.get("choices")
        if not isinstance(choices, list) or not choices:
            raise RuntimeExecutionError(
                "DeepSeek returned no completion choices.",
                code="provider_empty_response",
                provider=self.provider,
                model=self.model,
            )
        choice = choices[0]
        if not isinstance(choice, dict):
            raise RuntimeExecutionError(
                "DeepSeek returned an invalid completion choice.",
                code="provider_invalid_response",
                provider=self.provider,
                model=self.model,
            )
        finish_reason = choice.get("finish_reason")
        if finish_reason != "stop":
            raise RuntimeExecutionError(
                f"DeepSeek did not finish normally ({finish_reason!r}).",
                code="provider_incomplete_response",
                provider=self.provider,
                model=self.model,
            )
        message_body = choice.get("message")
        content = message_body.get("content") if isinstance(message_body, dict) else None
        if not isinstance(content, str) or not content.strip():
            raise RuntimeExecutionError(
                "DeepSeek returned an empty response.",
                code="provider_empty_response",
                provider=self.provider,
                model=self.model,
            )

        usage = body.get("usage") if isinstance(body.get("usage"), dict) else {}

        prompt_tokens = self._optional_int(usage.get("prompt_tokens"))
        completion_tokens = self._optional_int(usage.get("completion_tokens"))
        total_tokens = self._optional_int(usage.get("total_tokens"))
        provider_request_id = response.headers.get("x-request-id") or body.get("id")
        actual_model = body.get("model") if isinstance(body.get("model"), str) else self.model

        return RuntimeResult(
            output={
                "runtime": "deepseek",
                "provider": self.provider,
                "model": actual_model,
                "content": content,
            },
            provider=self.provider,
            model=actual_model,
            provider_request_id=(
                str(provider_request_id) if provider_request_id is not None else None
            ),
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=total_tokens,
            latency_ms=latency_ms,
        )

    @staticmethod
    def _optional_int(value: object) -> int | None:
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            return None
        return value
