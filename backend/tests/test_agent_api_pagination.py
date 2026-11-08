from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

import pytest

from app.api.pagination import (
    decode_agent_cursor,
    decode_event_cursor,
    encode_agent_cursor,
    encode_event_cursor,
)
from app.core.errors import AppError
from app.domain.pagination import AgentCursor, AgentEventCursor


def test_agent_cursor_round_trip() -> None:
    cursor = AgentCursor(
        created_at=datetime(2026, 11, 6, 12, 30, tzinfo=UTC),
        id=UUID("00000000-0000-0000-0000-000000000001"),
    )
    assert decode_agent_cursor(encode_agent_cursor(cursor)) == cursor


def test_event_cursor_round_trip() -> None:
    cursor = AgentEventCursor(
        occurred_at=datetime(2026, 11, 6, 12, 35, tzinfo=UTC),
        id=UUID("00000000-0000-0000-0000-000000000002"),
    )
    assert decode_event_cursor(encode_event_cursor(cursor)) == cursor


@pytest.mark.parametrize(
    "decoder",
    [decode_agent_cursor, decode_event_cursor],
)
def test_invalid_cursor_is_rejected(decoder: object) -> None:
    for value in ("not-a-cursor", "", "a" * 600, "eyJpZCI6ICJ4In0"):
        with pytest.raises(AppError) as exc_info:
            decoder(value)  # type: ignore[operator]
        assert exc_info.value.status_code == 400
        assert exc_info.value.code == "invalid_cursor"


def test_none_cursor_is_absent() -> None:
    assert decode_agent_cursor(None) is None
    assert decode_event_cursor(None) is None
