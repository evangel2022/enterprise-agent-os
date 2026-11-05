from __future__ import annotations

from datetime import UTC, datetime

from pydantic import BaseModel, ConfigDict, Field


def utc_now() -> datetime:
    return datetime.now(UTC)


class ResponseMeta(BaseModel):
    model_config = ConfigDict(extra="forbid")

    request_id: str
    timestamp: datetime = Field(default_factory=utc_now)


class ApiEnvelope[T](BaseModel):
    """The single success-envelope shape for every versioned API response."""

    model_config = ConfigDict(extra="forbid")

    data: T
    meta: ResponseMeta


class ErrorInfo(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str
    message: str
    details: dict[str, object] | None = None


class ErrorEnvelope(BaseModel):
    """The single error-envelope shape, including validation and 503 responses."""

    model_config = ConfigDict(extra="forbid")

    error: ErrorInfo
    meta: ResponseMeta
