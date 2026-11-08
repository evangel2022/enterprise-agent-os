from __future__ import annotations

from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.domain.models import MembershipRole


class MeData(BaseModel):
    """Minimal current-principal projection; no federated identity or claims."""

    model_config = ConfigDict(extra="forbid")

    id: UUID
    is_active: bool


class TenantMembershipSummary(BaseModel):
    """One active tenant membership safe for the current-user selector."""

    model_config = ConfigDict(extra="forbid")

    tenant_id: UUID
    tenant_slug: str
    tenant_name: str
    role: MembershipRole


class TenantDiscoveryData(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[TenantMembershipSummary]
