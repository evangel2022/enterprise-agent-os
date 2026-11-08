from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from app.core.rbac import Permission
from app.domain.exceptions import AgentInvalidLifecycleTransitionError
from app.domain.models import AgentAction, AgentStatus


class AgentLifecycleOperation(StrEnum):
    ACTIVATE = "activate"
    DISABLE = "disable"
    ARCHIVE = "archive"
    RESTORE = "restore"


@dataclass(frozen=True, slots=True)
class AgentTransition:
    operation: AgentLifecycleOperation
    from_status: AgentStatus
    to_status: AgentStatus
    permission: Permission
    action: AgentAction
    reason_required: bool


_TRANSITIONS: dict[tuple[AgentStatus, AgentLifecycleOperation], AgentTransition] = {
    (AgentStatus.DRAFT, AgentLifecycleOperation.ACTIVATE): AgentTransition(
        operation=AgentLifecycleOperation.ACTIVATE,
        from_status=AgentStatus.DRAFT,
        to_status=AgentStatus.ACTIVE,
        permission=Permission.AGENT_ACTIVATE,
        action=AgentAction.ACTIVATED,
        reason_required=False,
    ),
    (AgentStatus.DISABLED, AgentLifecycleOperation.ACTIVATE): AgentTransition(
        operation=AgentLifecycleOperation.ACTIVATE,
        from_status=AgentStatus.DISABLED,
        to_status=AgentStatus.ACTIVE,
        permission=Permission.AGENT_ACTIVATE,
        action=AgentAction.ACTIVATED,
        reason_required=False,
    ),
    (AgentStatus.ACTIVE, AgentLifecycleOperation.DISABLE): AgentTransition(
        operation=AgentLifecycleOperation.DISABLE,
        from_status=AgentStatus.ACTIVE,
        to_status=AgentStatus.DISABLED,
        permission=Permission.AGENT_DISABLE,
        action=AgentAction.DISABLED,
        reason_required=False,
    ),
    (AgentStatus.DRAFT, AgentLifecycleOperation.DISABLE): AgentTransition(
        operation=AgentLifecycleOperation.DISABLE,
        from_status=AgentStatus.DRAFT,
        to_status=AgentStatus.DISABLED,
        permission=Permission.AGENT_DISABLE,
        action=AgentAction.DISABLED,
        reason_required=False,
    ),
    (AgentStatus.DRAFT, AgentLifecycleOperation.ARCHIVE): AgentTransition(
        operation=AgentLifecycleOperation.ARCHIVE,
        from_status=AgentStatus.DRAFT,
        to_status=AgentStatus.ARCHIVED,
        permission=Permission.AGENT_ARCHIVE,
        action=AgentAction.ARCHIVED,
        reason_required=True,
    ),
    (AgentStatus.ACTIVE, AgentLifecycleOperation.ARCHIVE): AgentTransition(
        operation=AgentLifecycleOperation.ARCHIVE,
        from_status=AgentStatus.ACTIVE,
        to_status=AgentStatus.ARCHIVED,
        permission=Permission.AGENT_ARCHIVE,
        action=AgentAction.ARCHIVED,
        reason_required=True,
    ),
    (AgentStatus.DISABLED, AgentLifecycleOperation.ARCHIVE): AgentTransition(
        operation=AgentLifecycleOperation.ARCHIVE,
        from_status=AgentStatus.DISABLED,
        to_status=AgentStatus.ARCHIVED,
        permission=Permission.AGENT_ARCHIVE,
        action=AgentAction.ARCHIVED,
        reason_required=True,
    ),
    (AgentStatus.ARCHIVED, AgentLifecycleOperation.RESTORE): AgentTransition(
        operation=AgentLifecycleOperation.RESTORE,
        from_status=AgentStatus.ARCHIVED,
        to_status=AgentStatus.DRAFT,
        permission=Permission.AGENT_RESTORE,
        action=AgentAction.RESTORED,
        reason_required=True,
    ),
}

ALLOWED_TRANSITIONS: tuple[AgentTransition, ...] = tuple(_TRANSITIONS.values())


def resolve_transition(
    current_status: AgentStatus,
    operation: AgentLifecycleOperation | str,
) -> AgentTransition:
    try:
        resolved_operation = AgentLifecycleOperation(operation)
    except (TypeError, ValueError) as exc:
        raise AgentInvalidLifecycleTransitionError("Unknown Agent lifecycle operation.") from exc
    transition = _TRANSITIONS.get((current_status, resolved_operation))
    if transition is None:
        raise AgentInvalidLifecycleTransitionError(
            f"Agent status {current_status.value!r} cannot be {resolved_operation.value!r}."
        )
    return transition
