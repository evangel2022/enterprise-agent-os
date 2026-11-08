from __future__ import annotations

import json
from collections.abc import Mapping
from typing import Any

from app.domain.exceptions import AgentInvalidConfigurationError

ALLOWED_TOP_LEVEL_KEYS = frozenset({"schema_version", "tags", "declared_tools", "runtime"})
SUPPORTED_SCHEMA_VERSIONS = frozenset({1})
ALLOWED_RUNTIME_KEYS = frozenset(
    {"provider", "model", "system_prompt", "thinking", "temperature", "max_tokens"}
)
SUPPORTED_RUNTIME_PROVIDERS = frozenset({"deepseek"})
SUPPORTED_RUNTIME_MODELS = frozenset({"deepseek-flash"})
MAX_SYSTEM_PROMPT_LENGTH = 8000
MAX_RUNTIME_TOKENS = 8192
MAX_CONFIGURATION_BYTES = 65536


def _invalid(message: str) -> AgentInvalidConfigurationError:
    return AgentInvalidConfigurationError(message)


def _string_list(value: object, field: str) -> list[str]:
    if not isinstance(value, list):
        raise _invalid(f"{field} must be a JSON array of strings.")
    normalized: list[str] = []
    for item in value:
        if not isinstance(item, str) or not item.strip():
            raise _invalid(f"{field} must contain non-empty strings.")
        normalized.append(item)
    return normalized


def _runtime_config(value: object) -> dict[str, Any]:
    if not isinstance(value, Mapping):
        raise _invalid("configuration.runtime must be a JSON object.")
    unknown = set(value.keys()) - ALLOWED_RUNTIME_KEYS
    if unknown:
        raise _invalid(
            "configuration.runtime contains unsupported fields: "
            + ", ".join(sorted(str(key) for key in unknown))
            + "."
        )
    provider = value.get("provider")
    if provider not in SUPPORTED_RUNTIME_PROVIDERS:
        raise _invalid("configuration.runtime.provider must be deepseek.")
    model = value.get("model", "deepseek-flash")
    if model not in SUPPORTED_RUNTIME_MODELS:
        raise _invalid("configuration.runtime.model is not supported.")
    system_prompt = value.get("system_prompt", "")
    if not isinstance(system_prompt, str) or len(system_prompt) > MAX_SYSTEM_PROMPT_LENGTH:
        raise _invalid(
            f"configuration.runtime.system_prompt must be a string of at most "
            f"{MAX_SYSTEM_PROMPT_LENGTH} characters."
        )
    thinking = value.get("thinking", False)
    if not isinstance(thinking, bool):
        raise _invalid("configuration.runtime.thinking must be a boolean.")
    temperature = value.get("temperature", 0.7)
    if isinstance(temperature, bool) or not isinstance(temperature, int | float):
        raise _invalid("configuration.runtime.temperature must be a number.")
    if not 0 <= float(temperature) <= 2:
        raise _invalid("configuration.runtime.temperature must be between 0 and 2.")
    max_tokens = value.get("max_tokens", 2048)
    if isinstance(max_tokens, bool) or not isinstance(max_tokens, int):
        raise _invalid("configuration.runtime.max_tokens must be an integer.")
    if not 1 <= max_tokens <= MAX_RUNTIME_TOKENS:
        raise _invalid(
            f"configuration.runtime.max_tokens must be between 1 and {MAX_RUNTIME_TOKENS}."
        )
    return {
        "provider": provider,
        "model": model,
        "system_prompt": system_prompt,
        "thinking": thinking,
        "temperature": float(temperature),
        "max_tokens": max_tokens,
    }


def validate_agent_configuration(value: object) -> dict[str, Any]:
    """Validate and return a JSON-object configuration.

    Rules are deliberately at least as strict as migration 0006:
    - object only;
    - schema_version required and currently limited to 1;
    - only schema_version, tags, and declared_tools;
    - tags/declared_tools are arrays of non-empty strings;
    - deterministic encoded size <= 64 KiB;
    - no unknown fields are dropped;
    - non-finite/non-JSON values are rejected.
    """

    if not isinstance(value, Mapping):
        raise _invalid("configuration must be a JSON object.")

    keys = set(value.keys())
    if any(not isinstance(key, str) for key in keys):
        raise _invalid("configuration keys must be strings.")
    unknown = keys - ALLOWED_TOP_LEVEL_KEYS
    if unknown:
        raise _invalid(
            "configuration contains unsupported top-level fields: "
            + ", ".join(sorted(str(key) for key in unknown))
            + "."
        )

    if "schema_version" not in value:
        raise _invalid("configuration.schema_version is required.")

    version = value["schema_version"]
    if isinstance(version, bool) or not isinstance(version, int):
        raise _invalid("configuration.schema_version must be an integer.")
    if version not in SUPPORTED_SCHEMA_VERSIONS:
        raise _invalid(
            "configuration.schema_version is unsupported; supported versions: "
            + ", ".join(str(item) for item in sorted(SUPPORTED_SCHEMA_VERSIONS))
            + "."
        )

    normalized: dict[str, Any] = {"schema_version": version}
    if "tags" in value:
        normalized["tags"] = _string_list(value["tags"], "configuration.tags")
    if "declared_tools" in value:
        normalized["declared_tools"] = _string_list(
            value["declared_tools"],
            "configuration.declared_tools",
        )
    if "runtime" in value:
        normalized["runtime"] = _runtime_config(value["runtime"])

    try:
        encoded = json.dumps(
            normalized,
            sort_keys=True,
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise _invalid("configuration contains a non-JSON value.") from exc
    if len(encoded) > MAX_CONFIGURATION_BYTES:
        raise _invalid(f"configuration exceeds the {MAX_CONFIGURATION_BYTES}-byte limit.")
    return normalized
