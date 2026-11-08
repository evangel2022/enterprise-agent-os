from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.domain.models import AgentRiskLevel, AgentStatus, AgentType
from app.schemas.agents import AgentCreateRequest, AgentUpdateRequest, LifecycleRequest


def test_create_request_accepts_only_server_owned_absent_fields() -> None:
    payload = AgentCreateRequest(
        slug="agent-one",
        name="Agent One",
        description="description",
        agent_type=AgentType.ASSISTANT,
        risk_level=AgentRiskLevel.LOW,
        config={"schema_version": 1},
    )
    assert payload.slug == "agent-one"
    assert payload.config == {"schema_version": 1}


@pytest.mark.parametrize(
    "forbidden",
    [
        {"id": "00000000-0000-0000-0000-000000000001"},
        {"tenant_id": "00000000-0000-0000-0000-000000000001"},
        {"created_by": "00000000-0000-0000-0000-000000000001"},
        {"updated_by": "00000000-0000-0000-0000-000000000001"},
        {"status": "active"},
        {"revision": 2},
    ],
)
def test_create_request_rejects_server_owned_fields(forbidden: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        AgentCreateRequest(
            slug="agent-one",
            name="Agent One",
            description="description",
            agent_type="assistant",
            risk_level="low",
            config={"schema_version": 1},
            **forbidden,
        )


def test_update_request_rejects_lifecycle_and_identity_fields() -> None:
    for forbidden in (
        {"slug": "new-slug"},
        {"status": "active"},
        {"revision": 2},
        {"tenant_id": "00000000-0000-0000-0000-000000000001"},
        {"id": "00000000-0000-0000-0000-000000000001"},
        {"created_by": "00000000-0000-0000-0000-000000000001"},
        {"updated_by": "00000000-0000-0000-0000-000000000001"},
        {"archived_at": "2026-01-01T00:00:00Z"},
        {"archived_by": "00000000-0000-0000-0000-000000000001"},
    ):
        with pytest.raises(ValidationError):
            AgentUpdateRequest(name="Updated", **forbidden)


def test_update_request_accepts_mutable_fields() -> None:
    payload = AgentUpdateRequest(
        name="Updated",
        description="new description",
        agent_type=AgentType.WORKFLOW,
        risk_level=AgentRiskLevel.MEDIUM,
        config={"schema_version": 1, "tags": ["updated"]},
    )
    assert payload.name == "Updated"
    assert payload.agent_type is AgentType.WORKFLOW
    assert payload.risk_level is AgentRiskLevel.MEDIUM


def test_lifecycle_request_extra_field_is_rejected() -> None:
    with pytest.raises(ValidationError):
        LifecycleRequest(reason="ok", status=AgentStatus.ACTIVE)
    assert LifecycleRequest(reason="ok").reason == "ok"
