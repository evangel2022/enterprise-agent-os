from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict


class AgentSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    draft: int
    active: int
    disabled: int
    archived: int
    total: int


class RunSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    total: int
    queued: int
    running: int
    succeeded: int
    failed: int
    unknown_outcome: int
    before_dispatch_interrupted: int
    other_failed: int
    terminal_total: int
    success_rate: float | None
    failure_rate: float | None
    rate_denominator: str


class RunTrendBucket(BaseModel):
    model_config = ConfigDict(extra="forbid")

    date: date
    total: int
    succeeded: int
    failed: int
    unknown_outcome: int
    before_dispatch_interrupted: int


class OperationsSummaryResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    generated_at: datetime
    window: Literal["7d", "30d"]
    window_start: datetime
    window_end: datetime
    agents: AgentSummary
    runs: RunSummary
    trend: list[RunTrendBucket]
