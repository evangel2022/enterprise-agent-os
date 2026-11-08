from __future__ import annotations

import pytest

from app.core.rbac import Permission
from app.domain.agent_lifecycle import (
    ALLOWED_TRANSITIONS,
    AgentLifecycleOperation,
    resolve_transition,
)
from app.domain.exceptions import AgentInvalidLifecycleTransitionError
from app.domain.models import AgentAction, AgentStatus


def test_lifecycle_matrix_is_exact() -> None:
    actual = {
        (item.from_status, item.operation, item.to_status, item.permission, item.action)
        for item in ALLOWED_TRANSITIONS
    }
    assert actual == {
        (
            AgentStatus.DRAFT,
            AgentLifecycleOperation.ACTIVATE,
            AgentStatus.ACTIVE,
            Permission.AGENT_ACTIVATE,
            AgentAction.ACTIVATED,
        ),
        (
            AgentStatus.DISABLED,
            AgentLifecycleOperation.ACTIVATE,
            AgentStatus.ACTIVE,
            Permission.AGENT_ACTIVATE,
            AgentAction.ACTIVATED,
        ),
        (
            AgentStatus.ACTIVE,
            AgentLifecycleOperation.DISABLE,
            AgentStatus.DISABLED,
            Permission.AGENT_DISABLE,
            AgentAction.DISABLED,
        ),
        (
            AgentStatus.DRAFT,
            AgentLifecycleOperation.DISABLE,
            AgentStatus.DISABLED,
            Permission.AGENT_DISABLE,
            AgentAction.DISABLED,
        ),
        (
            AgentStatus.DRAFT,
            AgentLifecycleOperation.ARCHIVE,
            AgentStatus.ARCHIVED,
            Permission.AGENT_ARCHIVE,
            AgentAction.ARCHIVED,
        ),
        (
            AgentStatus.ACTIVE,
            AgentLifecycleOperation.ARCHIVE,
            AgentStatus.ARCHIVED,
            Permission.AGENT_ARCHIVE,
            AgentAction.ARCHIVED,
        ),
        (
            AgentStatus.DISABLED,
            AgentLifecycleOperation.ARCHIVE,
            AgentStatus.ARCHIVED,
            Permission.AGENT_ARCHIVE,
            AgentAction.ARCHIVED,
        ),
        (
            AgentStatus.ARCHIVED,
            AgentLifecycleOperation.RESTORE,
            AgentStatus.DRAFT,
            Permission.AGENT_RESTORE,
            AgentAction.RESTORED,
        ),
    }


@pytest.mark.parametrize(
    ("status", "operation"),
    [
        (AgentStatus.ACTIVE, AgentLifecycleOperation.ACTIVATE),
        (AgentStatus.DISABLED, AgentLifecycleOperation.DISABLE),
        (AgentStatus.ARCHIVED, AgentLifecycleOperation.ACTIVATE),
        (AgentStatus.ARCHIVED, AgentLifecycleOperation.DISABLE),
        (AgentStatus.ARCHIVED, AgentLifecycleOperation.ARCHIVE),
        (AgentStatus.DRAFT, AgentLifecycleOperation.RESTORE),
        (AgentStatus.ACTIVE, AgentLifecycleOperation.RESTORE),
        (AgentStatus.DISABLED, AgentLifecycleOperation.RESTORE),
    ],
)
def test_rejected_transitions(
    status: AgentStatus,
    operation: AgentLifecycleOperation,
) -> None:
    with pytest.raises(AgentInvalidLifecycleTransitionError):
        resolve_transition(status, operation)


def test_unknown_operation_is_rejected() -> None:
    with pytest.raises(AgentInvalidLifecycleTransitionError):
        resolve_transition(AgentStatus.DRAFT, "unknown")


def test_archive_and_restore_require_reason() -> None:
    for status, operation in (
        (AgentStatus.DRAFT, AgentLifecycleOperation.ARCHIVE),
        (AgentStatus.ACTIVE, AgentLifecycleOperation.ARCHIVE),
        (AgentStatus.DISABLED, AgentLifecycleOperation.ARCHIVE),
        (AgentStatus.ARCHIVED, AgentLifecycleOperation.RESTORE),
    ):
        assert resolve_transition(status, operation).reason_required is True

    assert (
        resolve_transition(AgentStatus.DRAFT, AgentLifecycleOperation.ACTIVATE).reason_required
        is False
    )
    assert (
        resolve_transition(AgentStatus.ACTIVE, AgentLifecycleOperation.DISABLE).reason_required
        is False
    )
