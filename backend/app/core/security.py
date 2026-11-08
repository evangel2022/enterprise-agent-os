from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Annotated
from uuid import UUID

from fastapi import Depends, Header, Request

from app.core.config import AppSettings
from app.core.errors import AppError
from app.core.jwt_validator import (
    JwksUnavailableError,
    JwtValidationError,
    JwtValidator,
    VerifiedIdentity,
)
from app.core.responses import get_request_id
from app.core.uow import RequestUnitOfWork, get_request_uow
from app.repositories.identity_repository import (
    IdentityIntegrityError,
    SqlAlchemyIdentityRepository,
)

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class AuthenticatedPrincipal:
    user_id: UUID
    is_active: bool


def build_jwt_validator(settings: AppSettings) -> JwtValidator | None:
    """Build the validator only when the complete OIDC configuration exists."""

    if not settings.oidc_configured:
        return None
    return JwtValidator(
        issuer=settings.oidc_issuer_url or "",
        audience=settings.oidc_audience or "",
        jwks_url=settings.oidc_jwks_url or "",
        allowed_algorithms=settings.oidc_algorithms,
        clock_skew_seconds=settings.oidc_clock_skew_seconds,
        jwks_cache_ttl_seconds=settings.oidc_jwks_cache_ttl_seconds,
        jwks_refresh_cooldown_seconds=settings.oidc_jwks_refresh_cooldown_seconds,
        http_timeout_seconds=settings.oidc_http_timeout_seconds,
        max_token_length=settings.oidc_max_token_length,
    )


def extract_bearer_token(authorization: str | None) -> str:
    if not authorization:
        raise AppError(
            status_code=401,
            code="authentication_required",
            message="A bearer access token is required.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    parts = authorization.strip().split()
    if len(parts) != 2 or parts[0].lower() != "bearer" or not parts[1]:
        raise AppError(
            status_code=401,
            code="invalid_token",
            message="The authorization header is not a valid bearer credential.",
            headers={"WWW-Authenticate": 'Bearer error="invalid_token"'},
        )
    return parts[1]


def _jwt_error_to_app_error(exc: JwtValidationError, request: Request) -> AppError:
    logger.info(
        "Authentication denied",
        extra={
            "request_id": get_request_id(request),
            "authentication_outcome": "denied",
            "failure_category": exc.category,
        },
    )
    if isinstance(exc, JwksUnavailableError):
        return AppError(
            status_code=503,
            code="identity_provider_unavailable",
            message="The identity provider is temporarily unavailable.",
        )
    return AppError(
        status_code=401,
        code="invalid_token",
        message="The bearer token could not be validated.",
        headers={"WWW-Authenticate": 'Bearer error="invalid_token"'},
    )


async def require_authenticated_principal(
    request: Request,
    uow: Annotated[RequestUnitOfWork, Depends(get_request_uow)],
    authorization: Annotated[str | None, Header(alias="Authorization")] = None,
) -> AuthenticatedPrincipal:
    validator: JwtValidator | None = getattr(request.app.state, "jwt_validator", None)
    if validator is None:
        logger.error(
            "OIDC authentication is not configured",
            extra={"request_id": get_request_id(request), "authentication_outcome": "denied"},
        )
        raise AppError(
            status_code=503,
            code="authentication_unavailable",
            message="Authentication is not configured for this deployment.",
        )

    token = extract_bearer_token(authorization)
    try:
        identity: VerifiedIdentity = await validator.validate(token)
    except JwtValidationError as exc:
        raise _jwt_error_to_app_error(exc, request) from exc

    repository = SqlAlchemyIdentityRepository(uow.session)
    try:
        local_identity = await repository.get_active_user_by_oidc_identity(
            issuer=identity.issuer,
            subject=identity.subject,
        )
    except IdentityIntegrityError as exc:
        logger.error(
            "Identity integrity failure",
            extra={
                "request_id": get_request_id(request),
                "authentication_outcome": "denied",
                "failure_category": "identity_integrity",
            },
        )
        raise AppError(
            status_code=403,
            code="access_denied",
            message="The local identity mapping is unavailable.",
        ) from exc

    if local_identity is None:
        logger.info(
            "Authenticated identity has no active local user",
            extra={
                "request_id": get_request_id(request),
                "authentication_outcome": "denied",
                "failure_category": "user_not_provisioned",
            },
        )
        raise AppError(
            status_code=403,
            code="user_not_provisioned",
            message="The authenticated identity is not provisioned for this application.",
        )

    logger.info(
        "Authentication succeeded",
        extra={
            "request_id": get_request_id(request),
            "authentication_outcome": "allowed",
            "user_id": str(local_identity.user_id),
        },
    )
    await uow.set_user_id(local_identity.user_id)
    return AuthenticatedPrincipal(
        user_id=local_identity.user_id,
        is_active=local_identity.is_active,
    )
