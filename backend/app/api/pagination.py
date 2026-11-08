from __future__ import annotations

import base64
import json
from datetime import datetime
from uuid import UUID

from app.core.errors import AppError
from app.domain.pagination import AgentCursor, AgentEventCursor, ExecutionRunCursor

_MAX_CURSOR_LENGTH = 512


def encode_agent_cursor(cursor: AgentCursor) -> str:
    return _encode({"created_at": cursor.created_at.isoformat(), "id": str(cursor.id)})


def encode_event_cursor(cursor: AgentEventCursor) -> str:
    return _encode({"occurred_at": cursor.occurred_at.isoformat(), "id": str(cursor.id)})


def encode_run_cursor(cursor: ExecutionRunCursor) -> str:
    return _encode({"created_at": cursor.created_at.isoformat(), "id": str(cursor.id)})


def decode_agent_cursor(value: str | None) -> AgentCursor | None:
    if value is None:
        return None
    payload = _decode(value)
    try:
        return AgentCursor(
            created_at=datetime.fromisoformat(str(payload["created_at"])),
            id=UUID(str(payload["id"])),
        )
    except (KeyError, TypeError, ValueError) as exc:
        raise _invalid_cursor() from exc


def decode_event_cursor(value: str | None) -> AgentEventCursor | None:
    if value is None:
        return None
    payload = _decode(value)
    try:
        return AgentEventCursor(
            occurred_at=datetime.fromisoformat(str(payload["occurred_at"])),
            id=UUID(str(payload["id"])),
        )
    except (KeyError, TypeError, ValueError) as exc:
        raise _invalid_cursor() from exc


def decode_run_cursor(value: str | None) -> ExecutionRunCursor | None:
    if value is None:
        return None
    payload = _decode(value)
    try:
        return ExecutionRunCursor(
            created_at=datetime.fromisoformat(str(payload["created_at"])),
            id=UUID(str(payload["id"])),
        )
    except (KeyError, TypeError, ValueError) as exc:
        raise _invalid_cursor() from exc


def _encode(payload: dict[str, str]) -> str:
    raw = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _decode(value: str) -> dict[str, object]:
    if not isinstance(value, str) or not value or len(value) > _MAX_CURSOR_LENGTH:
        raise _invalid_cursor()
    try:
        padded = value + "=" * (-len(value) % 4)
        payload = json.loads(base64.urlsafe_b64decode(padded.encode("ascii")))
    except (ValueError, UnicodeError) as exc:
        raise _invalid_cursor() from exc
    if not isinstance(payload, dict):
        raise _invalid_cursor()
    return payload


def _invalid_cursor() -> AppError:
    return AppError(
        status_code=400,
        code="invalid_cursor",
        message="The pagination cursor is invalid.",
    )
