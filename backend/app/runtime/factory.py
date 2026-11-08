from __future__ import annotations

from app.core.config import AppSettings
from app.domain.models import Agent
from app.runtime.base import AgentRuntime
from app.runtime.deepseek import DeepSeekRuntime
from app.runtime.deterministic import DeterministicEchoRuntime


def build_runtime(agent: Agent, settings: AppSettings | None) -> AgentRuntime:
    """Select the server-owned runtime from validated Agent configuration."""
    raw = agent.configuration.get("runtime")
    if not isinstance(raw, dict):
        return DeterministicEchoRuntime()

    provider = raw.get("provider")
    if provider != "deepseek":
        raise ValueError("Unsupported Agent runtime provider.")
    if settings is None:
        raise ValueError("DeepSeek runtime settings are unavailable.")
    model = raw.get("model", "deepseek-flash")
    system_prompt = raw.get("system_prompt", "")
    temperature = raw.get("temperature", 0.7)
    max_tokens = raw.get("max_tokens", 2048)
    if not isinstance(model, str) or not isinstance(system_prompt, str):
        raise ValueError("Invalid Agent runtime configuration.")
    if isinstance(temperature, bool) or not isinstance(temperature, int | float):
        raise ValueError("Invalid Agent runtime temperature.")
    if isinstance(max_tokens, bool) or not isinstance(max_tokens, int):
        raise ValueError("Invalid Agent runtime max_tokens.")
    return DeepSeekRuntime(
        settings=settings,
        model=model,
        system_prompt=system_prompt,
        temperature=float(temperature),
        max_tokens=max_tokens,
    )
