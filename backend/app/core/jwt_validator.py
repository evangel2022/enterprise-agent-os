from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any, Literal

import httpx
import jwt
from jwt.exceptions import InvalidTokenError

logger = logging.getLogger(__name__)

JwtErrorCategory = Literal[
    "malformed_token",
    "invalid_signature",
    "invalid_algorithm",
    "invalid_issuer",
    "invalid_audience",
    "token_expired",
    "token_not_yet_valid",
    "missing_claim",
    "unknown_signing_key",
    "jwks_unavailable",
    "invalid_key",
]

MAX_JWKS_BYTES = 1_048_576


class JwtValidationError(Exception):
    """A safe authentication failure that never contains token material."""

    def __init__(
        self,
        category: JwtErrorCategory,
        message: str = "Token validation failed.",
    ) -> None:
        super().__init__(message)
        self.category = category
        self.safe_message = message


class JwksUnavailableError(JwtValidationError):
    def __init__(self) -> None:
        super().__init__(
            "jwks_unavailable",
            "The identity provider signing keys are unavailable.",
        )


@dataclass(frozen=True, slots=True)
class VerifiedIdentity:
    issuer: str
    subject: str


class JwksCache:
    """Async, bounded JWKS cache with one bounded refresh on an unknown kid."""

    def __init__(
        self,
        *,
        url: str,
        timeout_seconds: float,
        cache_ttl_seconds: int,
        refresh_cooldown_seconds: int,
        client_factory: Callable[[], httpx.AsyncClient] | None = None,
    ) -> None:
        self._url = url
        self._timeout_seconds = timeout_seconds
        self._cache_ttl_seconds = cache_ttl_seconds
        self._refresh_cooldown_seconds = refresh_cooldown_seconds
        self._client_factory = client_factory or self._default_client
        self._keys: dict[str, dict[str, Any]] = {}
        self._fetched_at: float | None = None
        self._last_refresh_attempt: float | None = None
        self._last_unknown_refresh_at: float | None = None
        self._lock = asyncio.Lock()

    def _default_client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            timeout=self._timeout_seconds,
            follow_redirects=False,
            limits=httpx.Limits(max_connections=5, max_keepalive_connections=2),
        )

    async def get_key(self, kid: str) -> dict[str, Any]:
        async with self._lock:
            now = time.monotonic()
            fresh = (
                self._fetched_at is not None and now - self._fetched_at < self._cache_ttl_seconds
            )
            if fresh and kid in self._keys:
                return self._keys[kid]

            if self._fetched_at is None or not fresh:
                try:
                    await self._refresh_locked()
                except JwksUnavailableError:
                    if kid in self._keys:
                        # A previously trusted key remains usable when a refresh
                        # fails; an unknown kid still fails closed.
                        return self._keys[kid]
                    raise
                if kid in self._keys:
                    return self._keys[kid]
                raise JwtValidationError(
                    "unknown_signing_key",
                    "The token signing key is not trusted.",
                )

            # The cache is fresh but this kid is new. Refresh once, with a
            # cooldown so a stream of unknown kids cannot cause unbounded fetches.
            now = time.monotonic()
            if (
                self._last_unknown_refresh_at is not None
                and now - self._last_unknown_refresh_at < self._refresh_cooldown_seconds
            ):
                raise JwtValidationError(
                    "unknown_signing_key",
                    "The token signing key is not trusted.",
                )
            try:
                await self._refresh_locked()
            except JwksUnavailableError:
                if kid in self._keys:
                    return self._keys[kid]
                raise
            self._last_unknown_refresh_at = time.monotonic()
            if kid not in self._keys:
                raise JwtValidationError(
                    "unknown_signing_key",
                    "The token signing key is not trusted.",
                )
            return self._keys[kid]

    async def _refresh_locked(self) -> None:
        self._last_refresh_attempt = time.monotonic()
        try:
            async with self._client_factory() as client:
                response = await client.get(self._url)
                response.raise_for_status()
                if len(response.content) > MAX_JWKS_BYTES:
                    raise ValueError("JWKS response exceeds the size limit")
                payload = response.json()
        except Exception as exc:
            logger.warning(
                "JWKS refresh failed",
                extra={"error_type": type(exc).__name__, "jwks_host": self._safe_host()},
            )
            raise JwksUnavailableError() from exc

        if not isinstance(payload, Mapping):
            raise JwksUnavailableError()
        raw_keys = payload.get("keys")
        if not isinstance(raw_keys, list):
            raise JwksUnavailableError()

        keys: dict[str, dict[str, Any]] = {}
        for item in raw_keys:
            if not isinstance(item, dict):
                continue
            kid = item.get("kid")
            kty = item.get("kty")
            if not isinstance(kid, str) or not kid or not isinstance(kty, str) or not kty:
                continue
            if kid in keys:
                logger.warning("JWKS contains a duplicate kid; rejecting refresh")
                raise JwksUnavailableError()
            keys[kid] = item
        if not keys:
            raise JwksUnavailableError()
        self._keys = keys
        self._fetched_at = time.monotonic()

    def _safe_host(self) -> str:
        try:
            return httpx.URL(self._url).host or "unknown"
        except Exception:
            return "unknown"


class JwtValidator:
    """Strict JWT resource-server validation with configured JWKS only."""

    def __init__(
        self,
        *,
        issuer: str,
        audience: str,
        jwks_url: str,
        allowed_algorithms: tuple[str, ...],
        clock_skew_seconds: int,
        jwks_cache_ttl_seconds: int,
        jwks_refresh_cooldown_seconds: int,
        http_timeout_seconds: float,
        max_token_length: int = 8192,
        cache: JwksCache | None = None,
    ) -> None:
        if not issuer or not audience or not jwks_url:
            raise ValueError("issuer, audience, and jwks_url are required")
        if not allowed_algorithms or "none" in {a.lower() for a in allowed_algorithms}:
            raise ValueError("an explicit asymmetric algorithm allowlist is required")
        self._issuer = issuer
        self._audience = audience
        self._allowed_algorithms = frozenset(allowed_algorithms)
        self._clock_skew_seconds = clock_skew_seconds
        self._max_token_length = max_token_length
        self._cache = cache or JwksCache(
            url=jwks_url,
            timeout_seconds=http_timeout_seconds,
            cache_ttl_seconds=jwks_cache_ttl_seconds,
            refresh_cooldown_seconds=jwks_refresh_cooldown_seconds,
        )

    async def validate(self, token: str) -> VerifiedIdentity:
        if not isinstance(token, str) or not token or len(token) > self._max_token_length:
            raise JwtValidationError("malformed_token")

        try:
            header = jwt.get_unverified_header(token)
        except InvalidTokenError as exc:
            raise JwtValidationError("malformed_token") from exc

        if not isinstance(header, dict):
            raise JwtValidationError("malformed_token")
        algorithm = header.get("alg")
        if not isinstance(algorithm, str) or algorithm not in self._allowed_algorithms:
            raise JwtValidationError(
                "invalid_algorithm",
                "The token signing algorithm is not allowed.",
            )
        if algorithm.lower() == "none":
            raise JwtValidationError("invalid_algorithm")
        if header.get("jku") is not None or header.get("x5u") is not None:
            raise JwtValidationError(
                "invalid_algorithm",
                "The token contains a disallowed key URL.",
            )
        if header.get("crit"):
            raise JwtValidationError(
                "invalid_algorithm",
                "The token contains unsupported critical headers.",
            )
        kid = header.get("kid")
        if not isinstance(kid, str) or not kid:
            raise JwtValidationError(
                "missing_claim",
                "The token does not identify a signing key.",
            )

        try:
            jwk = await self._cache.get_key(kid)
        except JwksUnavailableError:
            raise
        except JwtValidationError:
            raise
        except Exception as exc:
            raise JwksUnavailableError() from exc

        try:
            signing_key = jwt.PyJWK(jwk, algorithm=algorithm).key
        except Exception as exc:
            raise JwtValidationError("invalid_key", "The signing key is invalid.") from exc

        options = {
            "require": ["exp", "iat", "sub"],
            "verify_signature": True,
            "verify_exp": True,
            "verify_nbf": True,
            "verify_iat": True,
            "verify_aud": True,
            "verify_iss": True,
        }
        try:
            claims = jwt.decode(
                token,
                signing_key,
                algorithms=[algorithm],
                audience=self._audience,
                issuer=self._issuer,
                leeway=self._clock_skew_seconds,
                options=options,
            )
        except jwt.ExpiredSignatureError as exc:
            raise JwtValidationError("token_expired", "The token has expired.") from exc
        except jwt.ImmatureSignatureError as exc:
            raise JwtValidationError(
                "token_not_yet_valid",
                "The token is not yet valid.",
            ) from exc
        except jwt.InvalidIssuerError as exc:
            raise JwtValidationError("invalid_issuer") from exc
        except jwt.InvalidAudienceError as exc:
            raise JwtValidationError("invalid_audience") from exc
        except jwt.MissingRequiredClaimError as exc:
            raise JwtValidationError("missing_claim") from exc
        except jwt.InvalidAlgorithmError as exc:
            raise JwtValidationError("invalid_algorithm") from exc
        except jwt.InvalidSignatureError as exc:
            raise JwtValidationError("invalid_signature") from exc
        except InvalidTokenError as exc:
            raise JwtValidationError("malformed_token") from exc

        issuer = claims.get("iss")
        subject = claims.get("sub")
        issued_at = claims.get("iat")
        if not isinstance(issuer, str) or issuer != self._issuer:
            raise JwtValidationError("invalid_issuer")
        if not isinstance(subject, str) or not subject or len(subject) > 255:
            raise JwtValidationError("missing_claim", "The token subject is invalid.")
        if not isinstance(issued_at, int | float):
            raise JwtValidationError("missing_claim", "The token issued-at claim is invalid.")
        if issued_at > time.time() + self._clock_skew_seconds:
            raise JwtValidationError("missing_claim", "The token issued-at claim is in the future.")
        return VerifiedIdentity(issuer=issuer, subject=subject)
