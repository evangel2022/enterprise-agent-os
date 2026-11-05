from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from fastapi import Header

from app.core.errors import AppError


@dataclass(frozen=True, slots=True)
class TenantContext:
    """Reserved tenant context.

    No user identity is inferred here. Until Keycloak/OIDC is integrated,
    tenant-scoped data routes must not be exposed: a client-provided header is
    not proof of membership. Phase 1-B will construct this object only from a
    validated token claim and set the PostgreSQL ``eaos.tenant_id`` session
    variable inside the same transaction as every tenant-scoped query.
    """

    tenant_id: UUID


async def resolve_tenant_context(
    x_tenant_id: str | None = Header(default=None, alias="X-Tenant-ID"),
) -> TenantContext:
    if x_tenant_id is None:
        raise AppError(
            status_code=400,
            code="tenant_context_required",
            message="A tenant context is required for this operation.",
        )
    try:
        return TenantContext(tenant_id=UUID(x_tenant_id))
    except ValueError as exc:
        raise AppError(
            status_code=400,
            code="invalid_tenant_context",
            message="The tenant context is not a valid UUID.",
        ) from exc
