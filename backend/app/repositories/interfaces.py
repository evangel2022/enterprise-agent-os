from __future__ import annotations

from typing import Protocol
from uuid import UUID

from app.domain.models import Tenant, TenantMembership, User


class TenantRepository(Protocol):
    async def get_by_id(self, tenant_id: UUID) -> Tenant | None: ...

    async def get_by_slug(self, slug: str) -> Tenant | None: ...

    async def add(self, tenant: Tenant) -> Tenant: ...


class UserRepository(Protocol):
    async def get_by_id(self, user_id: UUID) -> User | None: ...

    async def get_by_email(self, email: str) -> User | None: ...

    async def add(self, user: User) -> User: ...


class MembershipRepository(Protocol):
    async def get_for_user_and_tenant(
        self, *, user_id: UUID, tenant_id: UUID
    ) -> TenantMembership | None: ...

    async def list_for_tenant(self, tenant_id: UUID) -> list[TenantMembership]: ...

    async def add(self, membership: TenantMembership) -> TenantMembership: ...
