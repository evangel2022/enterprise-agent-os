from __future__ import annotations

import pytest

from app.api.etag import build_etag, parse_if_match
from app.core.errors import AppError


def test_build_etag_is_strong_and_revision_based() -> None:
    assert build_etag(1) == '"agent-r1"'
    assert build_etag(42) == '"agent-r42"'
    with pytest.raises(ValueError):
        build_etag(0)


@pytest.mark.parametrize("value", ['"agent-r3"', ' "agent-r3" ', '"agent-r999"'])
def test_parse_if_match_accepts_one_strong_etag(value: str) -> None:
    assert parse_if_match(value) >= 3


@pytest.mark.parametrize(
    "value",
    [
        None,
        "",
        "*",
        'W/"agent-r3"',
        '"agent-r0"',
        '"agent-r3", "agent-r4"',
        "agent-r3",
        '"agent-r3',
        '"other-r3"',
    ],
)
def test_parse_if_match_rejects_missing_or_invalid(value: str | None) -> None:
    with pytest.raises(AppError) as exc_info:
        parse_if_match(value)
    assert exc_info.value.status_code in {400, 428}


def test_parse_if_match_distinguishes_missing_and_invalid() -> None:
    with pytest.raises(AppError) as missing:
        parse_if_match(None)
    assert missing.value.status_code == 428
    with pytest.raises(AppError) as invalid:
        parse_if_match("wrong")
    assert invalid.value.status_code == 400
    assert invalid.value.code == "invalid_if_match"
