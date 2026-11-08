from __future__ import annotations

import math

import pytest

from app.domain.agent_config import (
    MAX_CONFIGURATION_BYTES,
    validate_agent_configuration,
)
from app.domain.exceptions import AgentInvalidConfigurationError


def test_valid_configuration_is_preserved() -> None:
    value = {
        "schema_version": 1,
        "tags": ["production", "stage-5.3"],
        "declared_tools": ["search", "calculator"],
    }
    assert validate_agent_configuration(value) == value


def test_deepseek_runtime_configuration_is_normalized() -> None:
    value = {
        "schema_version": 1,
        "tags": ["llm"],
        "declared_tools": ["search"],
        "runtime": {
            "provider": "deepseek",
            "model": "deepseek-flash",
            "system_prompt": "你是一个企业智能助手。",
            "thinking": False,
            "temperature": 0.7,
            "max_tokens": 2048,
        },
    }
    assert validate_agent_configuration(value) == value


@pytest.mark.parametrize(
    "runtime",
    [
        None,
        [],
        {"provider": "openai", "model": "deepseek-flash"},
        {"provider": "deepseek", "model": "deepseek-chat"},
        {"provider": "deepseek", "model": "deepseek-flash", "temperature": 3},
        {"provider": "deepseek", "model": "deepseek-flash", "max_tokens": 0},
        {"provider": "deepseek", "model": "deepseek-flash", "thinking": "no"},
        {"provider": "deepseek", "model": "deepseek-flash", "system_prompt": "x" * 8001},
        {"provider": "deepseek", "model": "deepseek-flash", "base_url": "https://evil.example"},
        {"provider": "deepseek", "model": "deepseek-flash", "api_key": "secret"},
    ],
)
def test_invalid_runtime_configuration_is_rejected(runtime: object) -> None:
    with pytest.raises(AgentInvalidConfigurationError):
        validate_agent_configuration(
            {"schema_version": 1, "runtime": runtime}  # type: ignore[dict-item]
        )


def test_minimal_configuration_is_valid() -> None:
    assert validate_agent_configuration({"schema_version": 1}) == {"schema_version": 1}


def test_model_mapping_is_accepted() -> None:
    from collections import UserDict

    value = UserDict({"schema_version": 1, "tags": ["mapped"]})
    assert validate_agent_configuration(value) == {
        "schema_version": 1,
        "tags": ["mapped"],
    }


@pytest.mark.parametrize(
    "value",
    [
        None,
        [],
        "not-an-object",
        1,
        True,
    ],
)
def test_non_object_configuration_is_rejected(value: object) -> None:
    with pytest.raises(AgentInvalidConfigurationError):
        validate_agent_configuration(value)


@pytest.mark.parametrize(
    "value",
    [
        {},
        {"tags": ["missing-version"]},
        {"schema_version": 0},
        {"schema_version": 2},
        {"schema_version": "1"},
        {"schema_version": 1.0},
        {"schema_version": True},
        {"schema_version": 1, "unknown": "x"},
        {"schema_version": 1, "tags": "not-a-list"},
        {"schema_version": 1, "tags": [1]},
        {"schema_version": 1, "tags": [""]},
        {"schema_version": 1, "declared_tools": {"tool": "x"}},
        {"schema_version": 1, "declared_tools": [None]},
        {"schema_version": 1, "declared_tools": [""]},
        {"schema_version": 1, "tags": ["x"], "declared_tools": ["y"], "secret": "no"},
    ],
)
def test_invalid_configuration_is_rejected(value: object) -> None:
    with pytest.raises(AgentInvalidConfigurationError):
        validate_agent_configuration(value)


def test_non_finite_value_is_rejected() -> None:
    with pytest.raises(AgentInvalidConfigurationError):
        validate_agent_configuration({"schema_version": 1, "tags": [math.nan]})


def test_non_json_value_is_rejected() -> None:
    with pytest.raises(AgentInvalidConfigurationError):
        validate_agent_configuration({"schema_version": 1, "tags": {b"bytes"}})


def test_oversized_configuration_is_rejected() -> None:
    with pytest.raises(AgentInvalidConfigurationError):
        validate_agent_configuration(
            {"schema_version": 1, "tags": ["a" * (MAX_CONFIGURATION_BYTES + 1)]}
        )


def test_unknown_key_is_not_silently_dropped() -> None:
    with pytest.raises(AgentInvalidConfigurationError) as exc_info:
        validate_agent_configuration({"schema_version": 1, "unknown": "must-not-drop"})
    assert "unsupported" in str(exc_info.value)
