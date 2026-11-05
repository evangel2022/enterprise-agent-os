from __future__ import annotations

from uuid import UUID

from pydantic import BaseModel, ConfigDict


class MeData(BaseModel):
    """Minimal current-principal projection; no federated identity or claims."""

    model_config = ConfigDict(extra="forbid")

    id: UUID
    is_active: bool
