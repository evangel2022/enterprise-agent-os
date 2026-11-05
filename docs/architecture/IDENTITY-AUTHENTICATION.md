# Identity Authentication Architecture

- **Status:** Phase 1-B Stage 3 backend implementation
- **Provider:** Keycloak 26.8.1
- **API model:** OAuth2/OIDC resource server
- **Last updated:** 2026-11-05

## Scope

This stage implements:

- strict bearer JWT validation;
- JWKS retrieval, caching, and refresh-on-unknown-key;
- local identity lookup by exact `(oidc_issuer, oidc_subject)`;
- a minimal authenticated principal;
- protected `/api/v1/me` and existing business routes;
- a public health/readiness surface.

It does **not** implement Console OIDC login, tenant membership/RBAC, RLS integration, Agent
persistence, or user self-service. The Console remains a Phase 1-A anonymous shell; Stage 3 Playwright
regression supplies a test-only bearer token to the API. A production Console login is a later
frontend stage.

## Configuration

All values are non-secret endpoint configuration and are loaded through the existing Pydantic settings
system.

| Variable                             | Purpose                                                                                    |
| ------------------------------------ | ------------------------------------------------------------------------------------------ |
| `OIDC_ISSUER_URL`                    | Exact browser-visible issuer, e.g. `http://localhost:8180/realms/enterprise-agent-os-test` |
| `OIDC_AUDIENCE`                      | Required API audience, e.g. `enterprise-agent-os-api`                                      |
| `OIDC_JWKS_URL`                      | Trusted JWKS endpoint used by host-run API                                                 |
| `OIDC_CONTAINER_JWKS_URL`            | JWKS endpoint used by the API container (`keycloak:8080`)                                  |
| `OIDC_ALLOWED_ALGORITHMS`            | Comma-separated asymmetric allowlist; default `RS256`                                      |
| `OIDC_JWKS_CACHE_TTL_SECONDS`        | JWKS cache lifetime; default 300                                                           |
| `OIDC_JWKS_REFRESH_COOLDOWN_SECONDS` | Throttle for unknown-kid refresh; default 5                                                |
| `OIDC_CLOCK_SKEW_SECONDS`            | Allowed clock skew; default 30                                                             |
| `OIDC_HTTP_TIMEOUT_SECONDS`          | JWKS network timeout; default 5                                                            |

Validation rules:

- issuer, audience, and JWKS URL must be supplied together;
- `none`, HMAC, and unlisted algorithms are rejected;
- staging/production require HTTPS and a JWKS URL on the issuer origin;
- local development may use a different JWKS host for Docker DNS, but the URL is still explicit
  trusted configuration and must be below the issuer path;
- a missing/incomplete OIDC configuration leaves protected routes closed with `503
authentication_unavailable`, while health remains available.

## JWT Validation

`app.core.jwt_validator.JwtValidator`:

1. Enforces a bounded token length and valid JWS structure.
2. Rejects `alg=none`, non-allowlisted algorithms, `jku`, `x5u`, and unsupported `crit` headers.
3. Requires a `kid` and fetches only the configured JWKS URL (no token-supplied URL).
4. Verifies signature through PyJWT/cryptography with the selected JWK.
5. Verifies exact `iss`, required `aud`, `exp`, `iat`, and `sub`; verifies `nbf` when present.
6. Applies configured clock skew and rejects future `iat`.
7. Never logs the token, Authorization header, or raw claims.

`JwksCache`:

- caches keys by `kid`;
- refreshes after TTL;
- refreshes once for an unknown `kid` with a cooldown lock;
- uses a bounded HTTP timeout and rejects redirects;
- rejects oversized or malformed JWKS responses;
- fails closed if no trusted key can verify the token.

## Local Identity Repository

`app.repositories.identity_repository.SqlAlchemyIdentityRepository` is the only federated identity
resolution boundary.

It selects only:

```text
users.id
users.is_active
users.oidc_issuer
users.oidc_subject
```

and filters exactly:

```sql
oidc_issuer = :issuer
AND oidc_subject = :subject
AND is_active = true
```

It returns a `LocalIdentity` DTO, never a full `User` ORM object. It has no email parameter and no
create/update path. A multiple-row result is treated as an integrity violation and denied.

## Authentication Dependency

`app.core.security.require_authenticated_principal`:

1. Requires a syntactically valid `Authorization: Bearer <token>` header.
2. Validates the JWT before local user lookup.
3. Resolves the active local identity.
4. Returns `AuthenticatedPrincipal(user_id, is_active)`.

Status mapping:

| Condition                                       | HTTP                                                                    |
| ----------------------------------------------- | ----------------------------------------------------------------------- |
| Missing/malformed bearer                        | 401 `authentication_required` / `invalid_token` with `WWW-Authenticate` |
| Invalid signature/claims/issuer/audience/expiry | 401 `invalid_token`                                                     |
| JWKS unavailable                                | 503 `identity_provider_unavailable`                                     |
| OIDC not configured                             | 503 `authentication_unavailable`                                        |
| Valid identity, no active local user            | 403 `user_not_provisioned`                                              |
| Identity integrity failure                      | 403 `access_denied`                                                     |

No JIT creation, email lookup, user list, or user search API exists.

## API Surface

Public:

- `GET /api/v1/health`
- `GET /api/v1/health/ready`

Protected:

- `GET /api/v1/agents`
- `GET /api/v1/agents/{agent_id}`
- `GET /api/v1/me`

`GET /api/v1/me` returns only:

```json
{ "id": "…", "is_active": true }
```

It does not return email, display name, OIDC issuer/subject, access/refresh tokens, or raw claims.

## Local Keycloak Integration

- Realm: `enterprise-agent-os-test`
- Test direct client: `enterprise-agent-os-test-direct`
- Test SPA client: `enterprise-agent-os-console-test`
- Direct Grant is enabled only on the test direct client; the SPA client uses Authorization Code + PKCE
  and rejects Direct Grant.
- Real integration helper:
  `pwsh -NoProfile -File scripts/verify-oidc-api.ps1 -EnvFile .env`
- Local user provisioning is an explicit out-of-band step:
  `scripts/provision-local-test-identity.ps1`; it is not called by an API route.

The API container uses `OIDC_CONTAINER_JWKS_URL` (`keycloak:8080`) while the token issuer remains the
browser-visible `localhost:8180`. Staging/production must use one HTTPS issuer/JWKS origin.

## Operational Boundaries

- No production Direct Grant or client secret is configured.
- The test realm is imported only through `docker-compose.test.yml`.
- `eaos_app` remains the runtime role and has only the four approved `users` columns.
- API image entrypoint remains Uvicorn-only; migrations are separate.
- Health is not coupled to Keycloak availability; JWKS outages deny protected requests, not health.
