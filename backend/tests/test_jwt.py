from __future__ import annotations

import base64
import json
import time
from typing import Any

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from app.core.jwt_validator import (
    JwksCache,
    JwksUnavailableError,
    JwtValidationError,
    JwtValidator,
)

ISSUER = "http://localhost:8180/realms/enterprise-agent-os-test"
AUDIENCE = "enterprise-agent-os-api"
KID = "test-key-1"
JWKS_URL = f"{ISSUER}/protocol/openid-connect/certs"


def _key_pair() -> tuple[Any, Any]:
    private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    public = private.public_key()
    return private, public


PRIVATE_KEY, PUBLIC_KEY = _key_pair()
OTHER_PRIVATE_KEY, OTHER_PUBLIC_KEY = _key_pair()


def _jwk(public_key: Any, kid: str) -> dict[str, Any]:
    value = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(public_key))
    value["kid"] = kid
    value["use"] = "sig"
    value["alg"] = "RS256"
    return value


def _token(
    *,
    private_key: Any = PRIVATE_KEY,
    kid: str = KID,
    algorithm: str = "RS256",
    headers: dict[str, Any] | None = None,
    claims: dict[str, Any] | None = None,
) -> str:
    now = int(time.time())
    payload: dict[str, Any] = {
        "iss": ISSUER,
        "aud": AUDIENCE,
        "sub": "test-subject",
        "iat": now,
        "exp": now + 300,
    }
    if claims:
        payload.update(claims)
    merged_headers = {"kid": kid, **({"alg": algorithm} if algorithm != "none" else {})}
    if headers:
        merged_headers.update(headers)
    if algorithm == "none":
        header = base64.urlsafe_b64encode(json.dumps(merged_headers).encode()).rstrip(b"=")
        body = base64.urlsafe_b64encode(json.dumps(payload).encode()).rstrip(b"=")
        return f"{header.decode()}.{body.decode()}."
    key = "hmac-test-secret-that-is-long-enough-123" if algorithm == "HS256" else private_key
    return jwt.encode(payload, key, algorithm=algorithm, headers=merged_headers)


class JwksServer:
    def __init__(self, keys: list[dict[str, Any]]) -> None:
        self.keys = keys
        self.calls = 0

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.calls += 1
        return httpx.Response(200, json={"keys": self.keys})

    def cache(self, *, ttl: int = 300, cooldown: int = 5) -> JwksCache:
        transport = httpx.MockTransport(self.handler)
        return JwksCache(
            url=JWKS_URL,
            timeout_seconds=2,
            cache_ttl_seconds=ttl,
            refresh_cooldown_seconds=cooldown,
            client_factory=lambda: httpx.AsyncClient(transport=transport),
        )


def _validator(cache: JwksCache, *, skew: int = 0) -> JwtValidator:
    return JwtValidator(
        issuer=ISSUER,
        audience=AUDIENCE,
        jwks_url=JWKS_URL,
        allowed_algorithms=("RS256",),
        clock_skew_seconds=skew,
        jwks_cache_ttl_seconds=300,
        jwks_refresh_cooldown_seconds=5,
        http_timeout_seconds=2,
        cache=cache,
    )


async def test_valid_token_is_cached() -> None:
    server = JwksServer([_jwk(PUBLIC_KEY, KID)])
    validator = _validator(server.cache())

    identity = await validator.validate(_token())
    again = await validator.validate(_token())

    assert identity.subject == "test-subject"
    assert identity.issuer == ISSUER
    assert again == identity
    assert server.calls == 1


async def test_invalid_signature_is_rejected() -> None:
    server = JwksServer([_jwk(PUBLIC_KEY, KID)])
    token = _token(private_key=OTHER_PRIVATE_KEY)

    with pytest.raises(JwtValidationError) as exc_info:
        await _validator(server.cache()).validate(token)

    assert exc_info.value.category == "invalid_signature"


async def test_expired_token_is_rejected() -> None:
    server = JwksServer([_jwk(PUBLIC_KEY, KID)])
    token = _token(claims={"exp": int(time.time()) - 5})

    with pytest.raises(JwtValidationError) as exc_info:
        await _validator(server.cache()).validate(token)

    assert exc_info.value.category == "token_expired"


async def test_future_nbf_is_rejected() -> None:
    server = JwksServer([_jwk(PUBLIC_KEY, KID)])
    token = _token(claims={"nbf": int(time.time()) + 60})

    with pytest.raises(JwtValidationError) as exc_info:
        await _validator(server.cache()).validate(token)

    assert exc_info.value.category == "token_not_yet_valid"


async def test_future_iat_is_rejected() -> None:
    server = JwksServer([_jwk(PUBLIC_KEY, KID)])
    token = _token(claims={"iat": int(time.time()) + 60})

    with pytest.raises(JwtValidationError) as exc_info:
        await _validator(server.cache()).validate(token)

    assert exc_info.value.category == "token_not_yet_valid"


async def test_wrong_issuer_is_rejected() -> None:
    server = JwksServer([_jwk(PUBLIC_KEY, KID)])
    token = _token(claims={"iss": "http://localhost:8180/realms/other"})

    with pytest.raises(JwtValidationError) as exc_info:
        await _validator(server.cache()).validate(token)

    assert exc_info.value.category == "invalid_issuer"


async def test_wrong_audience_is_rejected() -> None:
    server = JwksServer([_jwk(PUBLIC_KEY, KID)])
    token = _token(claims={"aud": "another-api"})

    with pytest.raises(JwtValidationError) as exc_info:
        await _validator(server.cache()).validate(token)

    assert exc_info.value.category == "invalid_audience"


@pytest.mark.parametrize("claim", ["sub", "iat", "exp"])
async def test_required_claims_are_enforced(claim: str) -> None:
    server = JwksServer([_jwk(PUBLIC_KEY, KID)])
    claims = {claim: None}
    token = _token(claims=claims)

    with pytest.raises(JwtValidationError) as exc_info:
        await _validator(server.cache()).validate(token)

    assert exc_info.value.category in {"missing_claim", "malformed_token"}


async def test_alg_none_is_rejected() -> None:
    server = JwksServer([_jwk(PUBLIC_KEY, KID)])
    token = _token(algorithm="none", headers={"kid": KID})

    with pytest.raises(JwtValidationError) as exc_info:
        await _validator(server.cache()).validate(token)

    assert exc_info.value.category == "invalid_algorithm"
    assert server.calls == 0


async def test_hmac_algorithm_is_rejected() -> None:
    server = JwksServer([_jwk(PUBLIC_KEY, KID)])
    token = _token(algorithm="HS256")

    with pytest.raises(JwtValidationError) as exc_info:
        await _validator(server.cache()).validate(token)

    assert exc_info.value.category == "invalid_algorithm"
    assert server.calls == 0


@pytest.mark.parametrize("header_name", ["jku", "x5u"])
async def test_jku_and_x5u_are_rejected_without_fetching(header_name: str) -> None:
    server = JwksServer([_jwk(PUBLIC_KEY, KID)])
    token = _token(headers={header_name: "https://attacker.invalid/jwks"})

    with pytest.raises(JwtValidationError) as exc_info:
        await _validator(server.cache()).validate(token)

    assert exc_info.value.category == "invalid_algorithm"
    assert server.calls == 0


async def test_unknown_kid_refreshes_jwks_once() -> None:
    server = JwksServer([_jwk(PUBLIC_KEY, KID)])
    validator = _validator(server.cache())
    await validator.validate(_token())

    token = _token(kid="rotated-key")
    with pytest.raises(JwtValidationError) as exc_info:
        await validator.validate(token)

    assert exc_info.value.category == "unknown_signing_key"
    assert server.calls == 2


async def test_key_rotation_is_accepted_without_restart() -> None:
    server = JwksServer([_jwk(PUBLIC_KEY, KID)])
    validator = _validator(server.cache())
    await validator.validate(_token())

    rotated_kid = "test-key-2"
    server.keys = [_jwk(PUBLIC_KEY, rotated_kid)]
    identity = await validator.validate(_token(kid=rotated_kid))

    assert identity.subject == "test-subject"
    assert server.calls == 2


async def test_jwks_unavailable_fails_closed() -> None:
    def unavailable(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("provider offline", request=request)

    transport = httpx.MockTransport(unavailable)
    cache = JwksCache(
        url=JWKS_URL,
        timeout_seconds=1,
        cache_ttl_seconds=300,
        refresh_cooldown_seconds=5,
        client_factory=lambda: httpx.AsyncClient(transport=transport),
    )

    with pytest.raises(JwksUnavailableError):
        await _validator(cache).validate(_token())


async def test_malformed_token_is_rejected_before_network() -> None:
    server = JwksServer([_jwk(PUBLIC_KEY, KID)])

    with pytest.raises(JwtValidationError) as exc_info:
        await _validator(server.cache()).validate("not-a-jwt")

    assert exc_info.value.category == "malformed_token"
    assert server.calls == 0


async def test_cache_ttl_forces_refresh() -> None:
    server = JwksServer([_jwk(PUBLIC_KEY, KID)])
    validator = _validator(server.cache(ttl=0))
    await validator.validate(_token())
    await validator.validate(_token())

    assert server.calls == 2


async def test_jwks_response_without_matching_kid_fails_closed() -> None:
    server = JwksServer([_jwk(OTHER_PUBLIC_KEY, "other-key")])

    with pytest.raises(JwtValidationError) as exc_info:
        await _validator(server.cache()).validate(_token())

    assert exc_info.value.category == "unknown_signing_key"


def test_signing_key_pem_round_trip() -> None:
    # Keep an explicit serialization check so test helpers cannot silently use
    # a malformed key in the token tests.
    pem = PRIVATE_KEY.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )
    assert pem.startswith(b"-----BEGIN PRIVATE KEY-----")
