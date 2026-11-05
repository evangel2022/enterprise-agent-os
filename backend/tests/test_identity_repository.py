from __future__ import annotations

import uuid

from sqlalchemy import event, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.models import User
from app.repositories.identity_repository import SqlAlchemyIdentityRepository

ISSUER = "http://localhost:8180/realms/enterprise-agent-os-test"
OTHER_ISSUER = "http://localhost:8180/realms/other"


async def _add_user(
    session: AsyncSession,
    *,
    email: str,
    issuer: str | None = ISSUER,
    subject: str | None = "subject-1",
    active: bool = True,
) -> User:
    user = User(
        email=email,
        display_name="Identity Test",
        is_active=active,
        oidc_issuer=issuer,
        oidc_subject=subject,
    )
    session.add(user)
    await session.commit()
    await session.refresh(user)
    return user


async def test_active_identity_is_found_by_exact_pair(sqlite_session: AsyncSession) -> None:
    user = await _add_user(sqlite_session, email="identity@example.invalid")
    repository = SqlAlchemyIdentityRepository(sqlite_session)

    identity = await repository.get_active_user_by_oidc_identity(
        issuer=ISSUER,
        subject="subject-1",
    )

    assert identity is not None
    assert identity.user_id == user.id
    assert identity.is_active is True


async def test_inactive_identity_is_denied(sqlite_session: AsyncSession) -> None:
    await _add_user(sqlite_session, email="inactive@example.invalid", active=False)
    repository = SqlAlchemyIdentityRepository(sqlite_session)

    assert (
        await repository.get_active_user_by_oidc_identity(
            issuer=ISSUER,
            subject="subject-1",
        )
        is None
    )


async def test_same_subject_different_issuer_does_not_match(
    sqlite_session: AsyncSession,
) -> None:
    await _add_user(sqlite_session, email="issuer@example.invalid")
    repository = SqlAlchemyIdentityRepository(sqlite_session)

    assert (
        await repository.get_active_user_by_oidc_identity(
            issuer=OTHER_ISSUER,
            subject="subject-1",
        )
        is None
    )


async def test_same_issuer_different_subject_does_not_match(
    sqlite_session: AsyncSession,
) -> None:
    await _add_user(sqlite_session, email="subject@example.invalid")
    repository = SqlAlchemyIdentityRepository(sqlite_session)

    assert (
        await repository.get_active_user_by_oidc_identity(
            issuer=ISSUER,
            subject="subject-2",
        )
        is None
    )


async def test_same_email_does_not_link_different_identity(
    sqlite_session: AsyncSession,
) -> None:
    await _add_user(
        sqlite_session,
        email="shared@example.invalid",
        subject="subject-1",
    )
    repository = SqlAlchemyIdentityRepository(sqlite_session)

    # The repository has no email input at all. A token for a different
    # issuer/subject cannot inherit the existing identity by reusing an email.
    assert (
        await repository.get_active_user_by_oidc_identity(
            issuer=OTHER_ISSUER,
            subject="subject-1",
        )
        is None
    )


async def test_identity_lookup_does_not_create_a_user(sqlite_session: AsyncSession) -> None:
    repository = SqlAlchemyIdentityRepository(sqlite_session)

    identity = await repository.get_active_user_by_oidc_identity(
        issuer=ISSUER,
        subject="unknown-subject",
    )

    assert identity is None
    assert await sqlite_session.scalar(select(func.count()).select_from(User)) == 0


async def test_query_projects_only_approved_identity_columns(
    sqlite_session: AsyncSession,
) -> None:
    await _add_user(sqlite_session, email="projection@example.invalid")
    statements: list[str] = []

    def capture(
        conn: object,
        cursor: object,
        statement: str,
        parameters: object,
        context: object,
        executemany: bool,
    ) -> None:
        statements.append(statement)

    engine = sqlite_session.bind
    assert engine is not None
    event.listen(engine.sync_engine, "before_cursor_execute", capture)
    try:
        await SqlAlchemyIdentityRepository(sqlite_session).get_active_user_by_oidc_identity(
            issuer=ISSUER,
            subject="subject-1",
        )
    finally:
        event.remove(engine.sync_engine, "before_cursor_execute", capture)

    identity_query = next(statement for statement in statements if "FROM users" in statement)
    assert "users.id" in identity_query
    assert "users.is_active" in identity_query
    assert "users.oidc_issuer" in identity_query
    assert "users.oidc_subject" in identity_query
    assert "users.email" not in identity_query
    assert "users.display_name" not in identity_query
    assert "users.*" not in identity_query
    assert "users.created_at" not in identity_query
    assert "users.updated_at" not in identity_query


def test_identity_dto_is_not_an_orm_entity() -> None:
    from app.repositories.identity_repository import LocalIdentity

    identity = LocalIdentity(user_id=uuid.uuid4(), is_active=True)
    assert not hasattr(identity, "email")
    assert not hasattr(identity, "display_name")
    assert not hasattr(identity, "oidc_subject")
