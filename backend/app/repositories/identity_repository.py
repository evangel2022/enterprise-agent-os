from __future__ import annotations

import logging
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.models import User

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class LocalIdentity:
    """Minimal identity projection safe to use for authentication."""

    user_id: UUID
    is_active: bool


class IdentityIntegrityError(Exception):
    """The users table returned an impossible identity result."""


class SqlAlchemyIdentityRepository:
    """The only application boundary that resolves a federated identity.

    The projection deliberately avoids selecting the full User ORM entity:
    the runtime role has column-level access only to id, oidc_issuer,
    oidc_subject, and is_active.
    """

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_active_user_by_oidc_identity(
        self,
        *,
        issuer: str,
        subject: str,
    ) -> LocalIdentity | None:
        statement = (
            select(
                User.id,
                User.is_active,
                User.oidc_issuer,
                User.oidc_subject,
            )
            .where(
                User.oidc_issuer == issuer,
                User.oidc_subject == subject,
                User.is_active.is_(True),
            )
            .limit(2)
        )
        result = await self._session.execute(statement)
        rows = result.all()
        if not rows:
            return None
        if len(rows) != 1:
            logger.critical(
                "Identity integrity violation: multiple users matched an OIDC identity",
                extra={"event": "identity_integrity_violation"},
            )
            raise IdentityIntegrityError("Multiple users matched an OIDC identity")
        row = rows[0]
        return LocalIdentity(user_id=row.id, is_active=row.is_active)
