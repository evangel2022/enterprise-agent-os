from __future__ import annotations

import re
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rbac import AuthorizationService, Permission
from app.core.tenancy import TenantContext
from app.domain.agent_config import validate_agent_configuration
from app.domain.agent_lifecycle import (
    AgentLifecycleOperation,
    AgentTransition,
    resolve_transition,
)
from app.domain.exceptions import (
    AgentArchivedError,
    AgentDuplicateSlugError,
    AgentEmptyUpdateError,
    AgentExpectedRevisionRequiredError,
    AgentInvalidInputError,
    AgentInvalidRiskError,
    AgentInvalidTypeError,
    AgentNotFoundError,
    AgentPermissionDeniedError,
    AgentRevisionConflictError,
)
from app.domain.models import (
    Agent,
    AgentAction,
    AgentEvent,
    AgentRiskLevel,
    AgentStatus,
    AgentType,
)
from app.domain.pagination import (
    AgentCursor,
    AgentEventCursor,
    AgentEventPage,
    AgentPage,
)
from app.repositories.agent_event_repository import AgentEventRepository
from app.repositories.agent_repository import AgentRepository

_REQUEST_ID_PATTERN = re.compile(r"^[A-Za-z0-9._:-]{8,128}$")
_SLUG_PATTERN = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
_MAX_NAME_LENGTH = 160
_MAX_DESCRIPTION_LENGTH = 4000
_MAX_REASON_LENGTH = 1000
_MAX_PAGE_SIZE = 100
_UNSET = object()


class AgentService:
    """Agent business service.

    Transaction ownership stays with the caller's RequestUnitOfWork. Every
    method uses the server-owned TenantContext for tenant scope and RBAC, and
    never commits or opens another transaction.
    """

    def __init__(
        self,
        session: AsyncSession,
        context: TenantContext,
        request_id: str,
        *,
        agent_repository: AgentRepository | None = None,
        event_repository: AgentEventRepository | None = None,
    ) -> None:
        if not isinstance(request_id, str) or not _REQUEST_ID_PATTERN.fullmatch(request_id):
            raise AgentInvalidInputError(
                "A server-generated request_id of 8-128 safe characters is required."
            )
        self._session = session
        self._context = context
        self._request_id = request_id
        self._agents = agent_repository or AgentRepository(session, context.tenant_id)
        self._events = event_repository or AgentEventRepository(session, context.tenant_id)

    def _require(self, permission: Permission) -> None:
        if not AuthorizationService.has_permission(self._context, permission):
            raise AgentPermissionDeniedError("The requested Agent operation is not permitted.")

    @staticmethod
    def _validate_slug(slug: object) -> str:
        if not isinstance(slug, str) or not (1 <= len(slug) <= 80):
            raise AgentInvalidInputError("slug must be a 1-80 character string.")
        if not _SLUG_PATTERN.fullmatch(slug):
            raise AgentInvalidInputError(
                "slug must contain lowercase letters, digits, and hyphen-separated segments."
            )
        return slug

    @staticmethod
    def _validate_name(name: object) -> str:
        if not isinstance(name, str) or not name.strip() or len(name) > _MAX_NAME_LENGTH:
            raise AgentInvalidInputError(
                f"name must be a non-empty string of at most {_MAX_NAME_LENGTH} characters."
            )
        return name

    @staticmethod
    def _validate_description(description: object) -> str:
        if not isinstance(description, str) or len(description) > _MAX_DESCRIPTION_LENGTH:
            raise AgentInvalidInputError(
                f"description must be a string of at most {_MAX_DESCRIPTION_LENGTH} characters."
            )
        return description

    @staticmethod
    def _validate_agent_type(value: object) -> AgentType:
        try:
            return AgentType(value)  # type: ignore[arg-type]
        except (TypeError, ValueError) as exc:
            raise AgentInvalidTypeError("agent_type is not supported.") from exc

    @staticmethod
    def _validate_risk_level(value: object) -> AgentRiskLevel:
        try:
            return AgentRiskLevel(value)  # type: ignore[arg-type]
        except (TypeError, ValueError) as exc:
            raise AgentInvalidRiskError("risk_level is not supported.") from exc

    @staticmethod
    def _validate_expected_revision(value: object) -> int:
        if value is None:
            raise AgentExpectedRevisionRequiredError(
                "expected_revision is required for this operation."
            )
        if isinstance(value, bool) or not isinstance(value, int) or value < 1:
            raise AgentInvalidInputError("expected_revision must be a positive integer.")
        return value

    @staticmethod
    def _validate_reason(reason: object, *, required: bool) -> str | None:
        if reason is None:
            if required:
                raise AgentInvalidInputError("A non-empty reason is required for this operation.")
            return None
        if not isinstance(reason, str) or not reason.strip():
            raise AgentInvalidInputError("reason must be a non-empty string.")
        if len(reason) > _MAX_REASON_LENGTH:
            raise AgentInvalidInputError(f"reason must be at most {_MAX_REASON_LENGTH} characters.")
        return reason

    @staticmethod
    def _is_duplicate_slug_error(exc: IntegrityError) -> bool:
        message = str(getattr(exc, "orig", exc)).lower()
        return "uq_agents_tenant_slug" in message or (
            "slug" in message
            and ("duplicate key" in message or "unique constraint failed" in message)
        )

    async def create_agent(
        self,
        *,
        slug: object,
        name: object,
        description: object,
        agent_type: object,
        risk_level: object,
        configuration: object,
    ) -> Agent:
        self._require(Permission.AGENT_CREATE)
        normalized_slug = self._validate_slug(slug)
        normalized_name = self._validate_name(name)
        normalized_description = self._validate_description(description)
        normalized_type = self._validate_agent_type(agent_type)
        normalized_risk = self._validate_risk_level(risk_level)
        normalized_config = validate_agent_configuration(configuration)

        agent = Agent(
            tenant_id=self._context.tenant_id,
            slug=normalized_slug,
            name=normalized_name,
            description=normalized_description,
            agent_type=normalized_type,
            status=AgentStatus.DRAFT,
            risk_level=normalized_risk,
            configuration=normalized_config,
            revision=1,
            created_by=self._context.user_id,
            updated_by=self._context.user_id,
        )
        try:
            agent = await self._agents.add(agent)
            await self._events.add(
                AgentEvent(
                    tenant_id=self._context.tenant_id,
                    agent_id=agent.id,
                    actor_user_id=self._context.user_id,
                    action=AgentAction.CREATED,
                    from_status=None,
                    to_status=AgentStatus.DRAFT,
                    reason=None,
                    revision=1,
                    request_id=self._request_id,
                    event_metadata={},
                )
            )
        except IntegrityError as exc:
            if self._is_duplicate_slug_error(exc):
                raise AgentDuplicateSlugError(
                    "An Agent with this slug already exists in the tenant."
                ) from exc
            raise
        return agent

    async def get_agent(self, agent_id: UUID) -> Agent:
        self._require(Permission.AGENT_READ)
        agent = await self._agents.get_by_id(agent_id)
        if agent is None:
            raise AgentNotFoundError("Agent not found.")
        return agent

    async def get_agent_by_slug(self, slug: str) -> Agent:
        self._require(Permission.AGENT_READ)
        agent = await self._agents.get_by_slug(slug)
        if agent is None:
            raise AgentNotFoundError("Agent not found.")
        return agent

    async def list_agents(
        self,
        *,
        status: AgentStatus | None = None,
        agent_type: AgentType | None = None,
        risk_level: AgentRiskLevel | None = None,
    ) -> list[Agent]:
        self._require(Permission.AGENT_READ)
        return await self._agents.list(
            status=status,
            agent_type=agent_type,
            risk_level=risk_level,
        )

    @staticmethod
    def _validate_page_size(page_size: object) -> int:
        if (
            isinstance(page_size, bool)
            or not isinstance(page_size, int)
            or not (1 <= page_size <= _MAX_PAGE_SIZE)
        ):
            raise AgentInvalidInputError(
                f"page_size must be an integer between 1 and {_MAX_PAGE_SIZE}."
            )
        return page_size

    async def list_agents_page(
        self,
        *,
        page_size: int = 50,
        cursor: AgentCursor | None = None,
        status: AgentStatus | None = None,
        agent_type: AgentType | None = None,
        risk_level: AgentRiskLevel | None = None,
    ) -> AgentPage:
        self._require(Permission.AGENT_READ)
        size = self._validate_page_size(page_size)
        items, next_cursor, has_more = await self._agents.list_page(
            limit=size,
            cursor=cursor,
            status=status,
            agent_type=agent_type,
            risk_level=risk_level,
        )
        return AgentPage(items=items, next_cursor=next_cursor, has_more=has_more)

    async def update_agent(
        self,
        agent_id: UUID,
        *,
        expected_revision: object,
        name: object = _UNSET,
        description: object = _UNSET,
        agent_type: object = _UNSET,
        risk_level: object = _UNSET,
        configuration: object = _UNSET,
    ) -> Agent:
        self._require(Permission.AGENT_UPDATE)
        revision = self._validate_expected_revision(expected_revision)
        existing = await self._agents.get_by_id(agent_id)
        if existing is None:
            raise AgentNotFoundError("Agent not found.")
        if existing.status is AgentStatus.ARCHIVED:
            raise AgentArchivedError("Archived Agents cannot be updated.")

        changes: dict[str, object] = {}
        if name is not _UNSET:
            changes["name"] = self._validate_name(name)
        if description is not _UNSET:
            changes["description"] = self._validate_description(description)
        if agent_type is not _UNSET:
            changes["agent_type"] = self._validate_agent_type(agent_type)
        if risk_level is not _UNSET:
            changes["risk_level"] = self._validate_risk_level(risk_level)
        if configuration is not _UNSET:
            changes["configuration"] = validate_agent_configuration(configuration)
        if not changes:
            raise AgentEmptyUpdateError("At least one mutable Agent field is required.")

        updated = await self._agents.update_fields(
            agent_id=agent_id,
            expected_revision=revision,
            values={**changes, "updated_by": self._context.user_id},
        )
        if updated is None:
            raise AgentRevisionConflictError(
                "The Agent revision is stale or the update lost a concurrent race."
            )

        await self._events.add(
            AgentEvent(
                tenant_id=self._context.tenant_id,
                agent_id=agent_id,
                actor_user_id=self._context.user_id,
                action=AgentAction.UPDATED,
                from_status=existing.status,
                to_status=updated.status,
                reason=None,
                revision=updated.revision,
                request_id=self._request_id,
                event_metadata={"changed_fields": sorted(changes)},
            )
        )
        return updated

    async def activate_agent(
        self,
        agent_id: UUID,
        *,
        expected_revision: object,
        reason: object = None,
    ) -> Agent:
        return await self._lifecycle(
            agent_id,
            expected_revision=expected_revision,
            operation=AgentLifecycleOperation.ACTIVATE,
            reason=reason,
        )

    async def disable_agent(
        self,
        agent_id: UUID,
        *,
        expected_revision: object,
        reason: object = None,
    ) -> Agent:
        return await self._lifecycle(
            agent_id,
            expected_revision=expected_revision,
            operation=AgentLifecycleOperation.DISABLE,
            reason=reason,
        )

    async def archive_agent(
        self,
        agent_id: UUID,
        *,
        expected_revision: object,
        reason: object,
    ) -> Agent:
        return await self._lifecycle(
            agent_id,
            expected_revision=expected_revision,
            operation=AgentLifecycleOperation.ARCHIVE,
            reason=reason,
        )

    async def restore_agent(
        self,
        agent_id: UUID,
        *,
        expected_revision: object,
        reason: object,
    ) -> Agent:
        return await self._lifecycle(
            agent_id,
            expected_revision=expected_revision,
            operation=AgentLifecycleOperation.RESTORE,
            reason=reason,
        )

    async def _lifecycle(
        self,
        agent_id: UUID,
        *,
        expected_revision: object,
        operation: AgentLifecycleOperation,
        reason: object,
    ) -> Agent:
        permission = {
            AgentLifecycleOperation.ACTIVATE: Permission.AGENT_ACTIVATE,
            AgentLifecycleOperation.DISABLE: Permission.AGENT_DISABLE,
            AgentLifecycleOperation.ARCHIVE: Permission.AGENT_ARCHIVE,
            AgentLifecycleOperation.RESTORE: Permission.AGENT_RESTORE,
        }[operation]
        self._require(permission)
        revision = self._validate_expected_revision(expected_revision)
        existing = await self._agents.get_by_id(agent_id)
        if existing is None:
            raise AgentNotFoundError("Agent not found.")

        transition: AgentTransition = resolve_transition(existing.status, operation)
        normalized_reason = self._validate_reason(
            reason,
            required=transition.reason_required,
        )
        values: dict[str, object] = {
            "status": transition.to_status,
            "updated_by": self._context.user_id,
        }
        if operation is AgentLifecycleOperation.ARCHIVE:
            values["archived_at"] = datetime.now(UTC)
            values["archived_by"] = self._context.user_id
        elif operation is AgentLifecycleOperation.RESTORE:
            values["archived_at"] = None
            values["archived_by"] = None

        updated = await self._agents.update_fields(
            agent_id=agent_id,
            expected_revision=revision,
            values=values,
        )
        if updated is None:
            raise AgentRevisionConflictError(
                "The Agent revision is stale or the lifecycle transition lost a concurrent race."
            )

        await self._events.add(
            AgentEvent(
                tenant_id=self._context.tenant_id,
                agent_id=agent_id,
                actor_user_id=self._context.user_id,
                action=transition.action,
                from_status=transition.from_status,
                to_status=transition.to_status,
                reason=normalized_reason,
                revision=updated.revision,
                request_id=self._request_id,
                event_metadata={},
            )
        )
        return updated

    async def list_events(self, agent_id: UUID) -> list[AgentEvent]:
        self._require(Permission.AUDIT_READ)
        agent = await self._agents.get_by_id(agent_id)
        if agent is None:
            raise AgentNotFoundError("Agent not found.")
        return await self._events.list_for_agent(agent_id)

    async def list_events_page(
        self,
        agent_id: UUID,
        *,
        page_size: int = 50,
        cursor: AgentEventCursor | None = None,
    ) -> AgentEventPage:
        self._require(Permission.AUDIT_READ)
        size = self._validate_page_size(page_size)
        agent = await self._agents.get_by_id(agent_id)
        if agent is None:
            raise AgentNotFoundError("Agent not found.")
        items, next_cursor, has_more = await self._events.list_for_agent_page(
            agent_id,
            limit=size,
            cursor=cursor,
        )
        return AgentEventPage(
            items=items,
            next_cursor=next_cursor,
            has_more=has_more,
        )
