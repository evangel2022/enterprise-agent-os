from __future__ import annotations

from collections.abc import AsyncIterator
from uuid import UUID

from fastapi import Request
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


class RequestUnitOfWork:
    """One request-scoped transaction and its connection/session.

    The transaction is owned by get_request_uow. Services and repositories must
    use ``uow.session`` and must not commit or roll back independently.
    """

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self._user_id: UUID | None = None
        self._tenant_id: UUID | None = None

    async def set_user_id(self, user_id: UUID) -> None:
        if self._user_id is not None and self._user_id != user_id:
            raise RuntimeError("The request user context cannot be changed.")
        await self._set_guc("eaos.user_id", str(user_id))
        self._user_id = user_id

    async def set_tenant_id(self, tenant_id: UUID) -> None:
        if self._user_id is None:
            raise RuntimeError("User context must be established before tenant context.")
        if self._tenant_id is not None and self._tenant_id != tenant_id:
            raise RuntimeError("The request tenant context cannot be changed.")
        await self._set_guc("eaos.tenant_id", str(tenant_id))
        self._tenant_id = tenant_id

    async def _set_guc(self, name: str, value: str) -> None:
        # Parameterized set_config; transaction-local. No string-concatenated SQL.
        await self.session.execute(
            text("SELECT set_config(:name, :value, true)"),
            {"name": name, "value": value},
        )


async def get_request_uow(request: Request) -> AsyncIterator[RequestUnitOfWork]:
    """Yield one UoW inside an explicit transaction.

    FastAPI finalizes yield dependencies after the endpoint. Normal return
    commits; any propagated exception rolls back. The session is then closed
    and its connection returned to the pool with transaction-local GUCs cleared.
    """

    session_factory = request.app.state.session_factory
    async with session_factory() as session:
        async with session.begin():
            yield RequestUnitOfWork(session)
