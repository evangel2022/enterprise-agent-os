from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from app.core.errors import AppError
from app.domain.models import MembershipRole


@dataclass(frozen=True, slots=True)
class TenantContext:
    """Server-constructed tenant authorization context.

    No field is copied from a request body or an unverified JWT claim. user_id
    comes from Stage 3 authentication; tenant_id, membership_id and role come
    from the local membership row after RLS-protected lookup.
    """

    user_id: UUID
    tenant_id: UUID
    membership_id: UUID
    role: MembershipRole


def parse_tenant_selection(value: str | None) -> UUID:
    """Validate the client tenant selector; it is not an authorization proof."""

    if value is None or not value.strip():
        raise AppError(
            status_code=400,
            code="tenant_selection_required",
            message="An X-Tenant-ID header is required for this operation.",
        )
    try:
        return UUID(value.strip())
    except ValueError as exc:
        raise AppError(
            status_code=400,
            code="invalid_tenant_selection",
            message="X-Tenant-ID must be a valid UUID.",
        ) from exc
