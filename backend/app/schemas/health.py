from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.common import utc_now

DependencyStatus = Literal["up", "down"]
ReadinessStatus = Literal["ready", "not_ready"]


class LivenessData(BaseModel):
    status: Literal["ok"] = "ok"
    service: str
    version: str
    environment: str
    timestamp: datetime


class DependencyCheck(BaseModel):
    name: str
    status: DependencyStatus
    latency_ms: float
    detail: str


class ReadinessData(BaseModel):
    status: ReadinessStatus
    checks: list[DependencyCheck]
    checked_at: datetime = Field(default_factory=utc_now)
