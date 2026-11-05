from __future__ import annotations

from fastapi import Request

from app.schemas.common import ApiEnvelope, ResponseMeta, utc_now

REQUEST_ID_FALLBACK = "unavailable"


def get_request_id(request: Request) -> str:
    candidate = getattr(request.state, "request_id", None)
    return candidate if isinstance(candidate, str) and candidate else REQUEST_ID_FALLBACK


def response_meta(request: Request) -> ResponseMeta:
    return ResponseMeta(request_id=get_request_id(request), timestamp=utc_now())


def envelope(data: object, request: Request) -> ApiEnvelope[object]:
    return ApiEnvelope[object](data=data, meta=response_meta(request))
