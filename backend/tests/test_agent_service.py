from __future__ import annotations

from uuid import UUID, uuid4

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.tenancy import TenantContext
from app.domain.agent_config import validate_agent_configuration
from app.domain.exceptions import (
    AgentArchivedError,
    AgentDuplicateSlugError,
    AgentEmptyUpdateError,
    AgentExpectedRevisionRequiredError,
    AgentInvalidConfigurationError,
    AgentInvalidInputError,
    AgentInvalidLifecycleTransitionError,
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
    MembershipRole,
)
from app.services.agent_service import AgentService

TENANT_A = UUID("71000000-0000-0000-0000-000000000001")
TENANT_B = UUID("71000000-0000-0000-0000-000000000002")
OWNER = UUID("72000000-0000-0000-0000-000000000001")
ADMIN = UUID("72000000-0000-0000-0000-000000000002")
OPERATOR = UUID("72000000-0000-0000-0000-000000000003")
AUDITOR = UUID("72000000-0000-0000-0000-000000000004")
VIEWER = UUID("72000000-0000-0000-0000-000000000005")
REQUEST_ID = "stage53-request-0001"


def _context(
    role: MembershipRole, user_id: UUID | None = None, tenant: UUID = TENANT_A
) -> TenantContext:
    return TenantContext(
        user_id=user_id or OWNER,
        tenant_id=tenant,
        membership_id=uuid4(),
        role=role,
    )


def _service(
    session: AsyncSession,
    *,
    role: MembershipRole = MembershipRole.OWNER,
    user_id: UUID = OWNER,
    tenant: UUID = TENANT_A,
    event_repository: object | None = None,
) -> AgentService:
    return AgentService(
        session,
        _context(role, user_id, tenant),
        REQUEST_ID,
        event_repository=event_repository,  # type: ignore[arg-type]
    )


async def _create(
    service: AgentService,
    *,
    slug: str = "stage53-agent",
    agent_type: AgentType = AgentType.ASSISTANT,
    risk_level: AgentRiskLevel = AgentRiskLevel.LOW,
    configuration: object | None = None,
) -> Agent:
    return await service.create_agent(
        slug=slug,
        name="Stage 5.3 Agent",
        description="Service test agent",
        agent_type=agent_type,
        risk_level=risk_level,
        configuration=configuration
        or {"schema_version": 1, "tags": ["stage53"], "declared_tools": []},
    )


async def _insert_agent(
    session: AsyncSession,
    *,
    status: AgentStatus = AgentStatus.DRAFT,
    revision: int = 1,
    slug: str | None = None,
    tenant: UUID = TENANT_A,
) -> Agent:
    agent = Agent(
        tenant_id=tenant,
        slug=slug or f"stage53-fixture-{uuid4().hex[:8]}",
        name="Fixture Agent",
        description="Fixture",
        agent_type=AgentType.ASSISTANT,
        status=status,
        risk_level=AgentRiskLevel.LOW,
        configuration={"schema_version": 1},
        revision=revision,
        created_by=OWNER,
        updated_by=OWNER,
    )
    if status is AgentStatus.ARCHIVED:
        from datetime import UTC, datetime

        agent.archived_at = datetime.now(UTC)
        agent.archived_by = OWNER
    session.add(agent)
    await session.flush()
    return agent


async def _event_count(session: AsyncSession, agent_id: UUID) -> int:
    result = await session.execute(select(AgentEvent).where(AgentEvent.agent_id == agent_id))
    return len(list(result.scalars().all()))


class FailingEventRepository:
    async def add(self, event: AgentEvent) -> AgentEvent:
        raise RuntimeError("forced event insert failure")

    async def list_for_agent(self, agent_id: UUID) -> list[AgentEvent]:
        return []


@pytest.mark.asyncio
async def test_create_agent_persists_draft_and_created_event(sqlite_session: AsyncSession) -> None:
    service = _service(sqlite_session)
    agent = await _create(service)
    assert agent.status is AgentStatus.DRAFT
    assert agent.revision == 1
    assert agent.tenant_id == TENANT_A
    assert agent.created_by == OWNER
    assert agent.updated_by == OWNER

    events = await service.list_events(agent.id)
    assert len(events) == 1
    event = events[0]
    assert event.action is AgentAction.CREATED
    assert event.actor_user_id == OWNER
    assert event.revision == 1
    assert event.request_id == REQUEST_ID
    assert event.from_status is None
    assert event.to_status is AgentStatus.DRAFT
    assert event.event_metadata == {}


@pytest.mark.asyncio
async def test_create_duplicate_slug_is_domain_conflict_and_no_partial_event(
    sqlite_session: AsyncSession,
) -> None:
    service = _service(sqlite_session)
    await _create(service, slug="stage53-duplicate")
    await sqlite_session.commit()
    with pytest.raises(AgentDuplicateSlugError):
        await _create(service, slug="stage53-duplicate")
    await sqlite_session.rollback()

    assert len((await sqlite_session.execute(select(Agent))).scalars().all()) == 1
    assert len((await sqlite_session.execute(select(AgentEvent))).scalars().all()) == 1


@pytest.mark.asyncio
async def test_invalid_configuration_and_type_leave_no_rows(sqlite_session: AsyncSession) -> None:
    service = _service(sqlite_session)
    with pytest.raises(AgentInvalidConfigurationError):
        await _create(service, slug="stage53-bad-config", configuration={"unknown": True})
    with pytest.raises(AgentInvalidTypeError):
        await service.create_agent(
            slug="stage53-bad-type",
            name="Bad type",
            description="",
            agent_type="unknown",
            risk_level=AgentRiskLevel.LOW,
            configuration={"schema_version": 1},
        )
    assert len((await sqlite_session.execute(select(Agent))).scalars().all()) == 0
    assert len((await sqlite_session.execute(select(AgentEvent))).scalars().all()) == 0


@pytest.mark.asyncio
async def test_get_by_slug_list_and_tenant_scope(sqlite_session: AsyncSession) -> None:
    service = _service(sqlite_session)
    agent = await _create(service, slug="stage53-listed")
    assert (await service.get_agent(agent.id)).id == agent.id
    assert (await service.get_agent_by_slug("stage53-listed")).id == agent.id
    assert [item.id for item in await service.list_agents()] == [agent.id]
    assert await service.list_agents(status=AgentStatus.ACTIVE) == []

    other = _service(sqlite_session, tenant=TENANT_B)
    with pytest.raises(AgentNotFoundError):
        await other.get_agent(agent.id)
    with pytest.raises(AgentNotFoundError):
        await other.get_agent_by_slug("stage53-listed")
    assert await other.list_agents() == []


@pytest.mark.asyncio
async def test_update_increments_revision_and_records_changed_fields(
    sqlite_session: AsyncSession,
) -> None:
    service = _service(sqlite_session)
    agent = await _create(service)
    updated = await service.update_agent(
        agent.id,
        expected_revision=1,
        name="Updated name",
        configuration={"schema_version": 1, "tags": ["updated"]},
    )
    assert updated.revision == 2
    assert updated.name == "Updated name"
    events = await service.list_events(agent.id)
    assert len(events) == 2
    update_event = events[-1]
    assert update_event.action is AgentAction.UPDATED
    assert update_event.revision == 2
    assert update_event.event_metadata == {"changed_fields": ["configuration", "name"]}
    serialized = str(update_event.event_metadata)
    assert "updated" not in serialized
    assert "schema_version" not in serialized


@pytest.mark.asyncio
async def test_empty_update_and_stale_revision_do_not_write_events(
    sqlite_session: AsyncSession,
) -> None:
    service = _service(sqlite_session)
    agent = await _create(service)
    with pytest.raises(AgentEmptyUpdateError):
        await service.update_agent(agent.id, expected_revision=1)
    with pytest.raises(AgentRevisionConflictError):
        await service.update_agent(agent.id, expected_revision=99, name="stale")
    assert await _event_count(sqlite_session, agent.id) == 1
    assert agent.revision == 1
    assert agent.name == "Stage 5.3 Agent"


@pytest.mark.asyncio
async def test_missing_expected_revision_is_domain_error(sqlite_session: AsyncSession) -> None:
    service = _service(sqlite_session)
    agent = await _create(service)
    with pytest.raises(AgentExpectedRevisionRequiredError):
        await service.update_agent(agent.id, expected_revision=None, name="x")
    with pytest.raises(AgentInvalidInputError):
        await service.update_agent(agent.id, expected_revision=0, name="x")
    assert await _event_count(sqlite_session, agent.id) == 1


@pytest.mark.asyncio
async def test_lifecycle_transitions_revisions_and_events(sqlite_session: AsyncSession) -> None:
    service = _service(sqlite_session)
    agent = await _create(service)

    active = await service.activate_agent(agent.id, expected_revision=1)
    assert active.status is AgentStatus.ACTIVE
    assert active.revision == 2

    disabled = await service.disable_agent(agent.id, expected_revision=2)
    assert disabled.status is AgentStatus.DISABLED
    assert disabled.revision == 3

    active_again = await service.activate_agent(agent.id, expected_revision=3)
    assert active_again.status is AgentStatus.ACTIVE
    assert active_again.revision == 4

    archived = await service.archive_agent(
        agent.id,
        expected_revision=4,
        reason="Retiring this Agent.",
    )
    assert archived.status is AgentStatus.ARCHIVED
    assert archived.revision == 5
    assert archived.archived_at is not None
    assert archived.archived_by == OWNER

    with pytest.raises(AgentArchivedError):
        await service.update_agent(agent.id, expected_revision=5, name="archived")

    restored = await service.restore_agent(
        agent.id,
        expected_revision=5,
        reason="Bring back for review.",
    )
    assert restored.status is AgentStatus.DRAFT
    assert restored.revision == 6
    assert restored.archived_at is None
    assert restored.archived_by is None

    events = await service.list_events(agent.id)
    assert [event.action for event in events] == [
        AgentAction.CREATED,
        AgentAction.ACTIVATED,
        AgentAction.DISABLED,
        AgentAction.ACTIVATED,
        AgentAction.ARCHIVED,
        AgentAction.RESTORED,
    ]
    assert [event.revision for event in events] == [1, 2, 3, 4, 5, 6]
    assert all(event.actor_user_id == OWNER for event in events)
    assert events[4].reason == "Retiring this Agent."
    assert events[5].reason == "Bring back for review."


@pytest.mark.asyncio
async def test_invalid_transitions_and_missing_reasons_leave_state_unchanged(
    sqlite_session: AsyncSession,
) -> None:
    service = _service(sqlite_session)
    agent = await _create(service)

    with pytest.raises(AgentInvalidLifecycleTransitionError):
        await service.restore_agent(agent.id, expected_revision=1, reason="not archived")
    with pytest.raises(AgentInvalidInputError):
        await service.archive_agent(agent.id, expected_revision=1, reason="")

    assert agent.status is AgentStatus.DRAFT
    assert agent.revision == 1
    assert await _event_count(sqlite_session, agent.id) == 1


@pytest.mark.asyncio
async def test_service_does_not_commit(sqlite_session: AsyncSession) -> None:
    service = _service(sqlite_session)
    await _create(service, slug="stage53-uncommitted")
    await sqlite_session.rollback()
    assert len((await sqlite_session.execute(select(Agent))).scalars().all()) == 0
    assert len((await sqlite_session.execute(select(AgentEvent))).scalars().all()) == 0


@pytest.mark.asyncio
async def test_event_insert_failure_rolls_back_create(sqlite_session: AsyncSession) -> None:
    service = AgentService(
        sqlite_session,
        _context(MembershipRole.OWNER),
        REQUEST_ID,
        event_repository=FailingEventRepository(),  # type: ignore[arg-type]
    )
    with pytest.raises(RuntimeError, match="forced event insert failure"):
        await _create(service, slug="stage53-event-fail-create")
    await sqlite_session.rollback()
    assert len((await sqlite_session.execute(select(Agent))).scalars().all()) == 0
    assert len((await sqlite_session.execute(select(AgentEvent))).scalars().all()) == 0


@pytest.mark.asyncio
async def test_event_insert_failure_rolls_back_update_and_lifecycle(
    sqlite_session: AsyncSession,
) -> None:
    service = _service(sqlite_session)
    agent = await _create(service)
    agent_id = agent.id
    await sqlite_session.commit()
    failing = AgentService(
        sqlite_session,
        _context(MembershipRole.OWNER),
        REQUEST_ID,
        event_repository=FailingEventRepository(),  # type: ignore[arg-type]
    )
    with pytest.raises(RuntimeError, match="forced event insert failure"):
        await failing.update_agent(agent_id, expected_revision=1, name="must rollback")
    await sqlite_session.rollback()

    fresh = (await sqlite_session.execute(select(Agent).where(Agent.id == agent_id))).scalar_one()
    assert fresh.name == "Stage 5.3 Agent"
    assert fresh.revision == 1
    assert await _event_count(sqlite_session, agent_id) == 1

    with pytest.raises(RuntimeError, match="forced event insert failure"):
        await failing.activate_agent(agent_id, expected_revision=1)
    await sqlite_session.rollback()
    fresh = (await sqlite_session.execute(select(Agent).where(Agent.id == agent_id))).scalar_one()
    assert fresh.status is AgentStatus.DRAFT
    assert fresh.revision == 1
    assert await _event_count(sqlite_session, agent_id) == 1


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("role", "allowed"),
    [
        (MembershipRole.OWNER, True),
        (MembershipRole.ADMIN, True),
        (MembershipRole.OPERATOR, True),
        (MembershipRole.AUDITOR, False),
        (MembershipRole.VIEWER, False),
    ],
)
async def test_create_rbac_matrix(
    sqlite_session: AsyncSession,
    role: MembershipRole,
    allowed: bool,
) -> None:
    service = _service(sqlite_session, role=role)
    if allowed:
        agent = await _create(service, slug=f"stage53-create-{role.value}")
        assert agent.id is not None
    else:
        with pytest.raises(AgentPermissionDeniedError):
            await _create(service, slug=f"stage53-create-{role.value}")
        assert len((await sqlite_session.execute(select(Agent))).scalars().all()) == 0


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("role", "allowed"),
    [
        (MembershipRole.OWNER, True),
        (MembershipRole.ADMIN, True),
        (MembershipRole.OPERATOR, True),
        (MembershipRole.AUDITOR, False),
        (MembershipRole.VIEWER, False),
    ],
)
async def test_update_rbac_matrix(
    sqlite_session: AsyncSession,
    role: MembershipRole,
    allowed: bool,
) -> None:
    owner_service = _service(sqlite_session)
    agent = await _create(owner_service, slug=f"stage53-update-{role.value}")
    service = _service(sqlite_session, role=role)
    if allowed:
        updated = await service.update_agent(
            agent.id, expected_revision=1, name=f"{role.value} update"
        )
        assert updated.revision == 2
    else:
        with pytest.raises(AgentPermissionDeniedError):
            await service.update_agent(agent.id, expected_revision=1, name="denied")
        assert agent.revision == 1
        assert await _event_count(sqlite_session, agent.id) == 1


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("role", "allowed"),
    [
        (MembershipRole.OWNER, True),
        (MembershipRole.ADMIN, True),
        (MembershipRole.OPERATOR, False),
        (MembershipRole.AUDITOR, False),
        (MembershipRole.VIEWER, False),
    ],
)
async def test_activate_rbac_matrix(
    sqlite_session: AsyncSession,
    role: MembershipRole,
    allowed: bool,
) -> None:
    owner_service = _service(sqlite_session)
    agent = await _create(owner_service, slug=f"stage53-activate-{role.value}")
    service = _service(sqlite_session, role=role)
    if allowed:
        assert (
            await service.activate_agent(agent.id, expected_revision=1)
        ).status is AgentStatus.ACTIVE
    else:
        with pytest.raises(AgentPermissionDeniedError):
            await service.activate_agent(agent.id, expected_revision=1)
        assert agent.status is AgentStatus.DRAFT
        assert await _event_count(sqlite_session, agent.id) == 1


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("role", "allowed"),
    [
        (MembershipRole.OWNER, True),
        (MembershipRole.ADMIN, True),
        (MembershipRole.OPERATOR, False),
        (MembershipRole.AUDITOR, False),
        (MembershipRole.VIEWER, False),
    ],
)
async def test_disable_archive_restore_rbac_matrix(
    sqlite_session: AsyncSession,
    role: MembershipRole,
    allowed: bool,
) -> None:
    active = await _insert_agent(sqlite_session, status=AgentStatus.ACTIVE)
    archived = await _insert_agent(sqlite_session, status=AgentStatus.ARCHIVED)
    service = _service(sqlite_session, role=role)

    if allowed:
        assert (
            await service.disable_agent(active.id, expected_revision=1)
        ).status is AgentStatus.DISABLED
        assert (
            await service.archive_agent(active.id, expected_revision=2, reason="archive")
        ).status is AgentStatus.ARCHIVED
        assert (
            await service.restore_agent(archived.id, expected_revision=1, reason="restore")
        ).status is AgentStatus.DRAFT
    else:
        with pytest.raises(AgentPermissionDeniedError):
            await service.disable_agent(active.id, expected_revision=1)
        with pytest.raises(AgentPermissionDeniedError):
            await service.archive_agent(archived.id, expected_revision=1, reason="archive")
        with pytest.raises(AgentPermissionDeniedError):
            await service.restore_agent(archived.id, expected_revision=1, reason="restore")
        assert active.status is AgentStatus.ACTIVE
        assert archived.status is AgentStatus.ARCHIVED
        assert await _event_count(sqlite_session, active.id) == 0
        assert await _event_count(sqlite_session, archived.id) == 0


@pytest.mark.asyncio
async def test_foreign_tenant_mutations_are_not_found(sqlite_session: AsyncSession) -> None:
    owner_service = _service(sqlite_session)
    agent = await _create(owner_service)
    other = _service(sqlite_session, tenant=TENANT_B)
    with pytest.raises(AgentNotFoundError):
        await other.update_agent(agent.id, expected_revision=1, name="foreign")
    with pytest.raises(AgentNotFoundError):
        await other.archive_agent(agent.id, expected_revision=1, reason="foreign")
    with pytest.raises(AgentNotFoundError):
        await other.restore_agent(agent.id, expected_revision=1, reason="foreign")
    assert agent.revision == 1
    assert await _event_count(sqlite_session, agent.id) == 1


def test_configuration_validator_is_reused() -> None:
    assert validate_agent_configuration({"schema_version": 1}) == {"schema_version": 1}


def test_service_has_no_physical_delete() -> None:
    assert not hasattr(AgentService, "delete_agent")
    assert not hasattr(AgentService, "purge_agent")
