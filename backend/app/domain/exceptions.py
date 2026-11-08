"""Stable Agent domain errors.

The service layer deliberately does not depend on FastAPI or HTTP status codes.
Stage 5.4 will translate these outcomes at the API boundary.
"""

from __future__ import annotations


class AgentDomainError(Exception):
    """Base class for expected Agent domain failures."""

    code = "agent_domain_error"

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class AgentNotFoundError(AgentDomainError):
    code = "agent_not_found"


class AgentDuplicateSlugError(AgentDomainError):
    code = "agent_slug_conflict"


class AgentInvalidConfigurationError(AgentDomainError):
    code = "invalid_agent_configuration"


class AgentInvalidLifecycleTransitionError(AgentDomainError):
    code = "invalid_agent_lifecycle_transition"


class AgentExpectedRevisionRequiredError(AgentDomainError):
    code = "agent_expected_revision_required"


class AgentRevisionConflictError(AgentDomainError):
    code = "agent_revision_conflict"


class AgentPermissionDeniedError(AgentDomainError):
    code = "agent_permission_denied"


class AgentInvalidTypeError(AgentDomainError):
    code = "invalid_agent_type"


class AgentInvalidRiskError(AgentDomainError):
    code = "invalid_agent_risk"


class AgentInvalidInputError(AgentDomainError):
    code = "invalid_agent_input"


class AgentArchivedError(AgentDomainError):
    code = "agent_archived"


class AgentEmptyUpdateError(AgentDomainError):
    code = "agent_empty_update"
