from __future__ import annotations

import re

from app.core.errors import AppError

_ETAG_PATTERN = re.compile(r'^"agent-r([1-9][0-9]*)"$')


def build_etag(revision: int) -> str:
    if revision < 1:
        raise ValueError("revision must be positive")
    return f'"agent-r{revision}"'


def parse_if_match(value: str | None) -> int:
    if value is None:
        raise AppError(
            status_code=428,
            code="if_match_required",
            message="If-Match is required for Agent mutation.",
        )
    candidate = value.strip()
    if candidate.startswith("W/") or candidate == "*" or "," in candidate:
        raise _invalid_if_match()
    match = _ETAG_PATTERN.fullmatch(candidate)
    if match is None:
        raise _invalid_if_match()
    return int(match.group(1))


def _invalid_if_match() -> AppError:
    return AppError(
        status_code=400,
        code="invalid_if_match",
        message="If-Match must be exactly one strong Agent ETag.",
    )
