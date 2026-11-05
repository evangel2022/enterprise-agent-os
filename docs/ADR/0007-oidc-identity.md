# ADR-0007: OIDC Identity with Keycloak

- **Status:** Accepted — Keycloak infrastructure and backend OIDC/JWT authentication implemented in
  Stage 3; Console login and tenant/RBAC integration pending
- **Date:** 2026-11-05
- **Phase:** 1-B
- **Related:** [Phase 1-B audit](../PHASE-1B-AUDIT.md), OpenSpec change
  `phase-1-b-identity-tenancy-registry`

## Context

Phase 1-A has no authentication. Every business route is anonymous, the Console has no login or user
concept, and the API schema stores no federated identity fields. Phase 1-B must establish a trustworthy
principal before it can enforce tenant membership or agent permissions.

The target identity provider is Keycloak. Local development must be reproducible without committing
production credentials. Tokens must not be trusted merely because they decode.

## Decision

### Provider and flow

- Add **Keycloak 26.8.1** to local Docker Compose, with a dedicated PostgreSQL 16 database service for
  Keycloak. Pin the image content digest during implementation.
- Development uses the Quarkus distribution in dev mode with realm import. Production deployment,
  clustering, TLS termination, and hardened Keycloak operations are outside Phase 1-B.
- Realm: `enterprise-agent-os`.
- Public SPA client: `enterprise-agent-os-console`.
- API audience: `enterprise-agent-os-api`, added to access tokens by a Keycloak audience mapper.
- Use OIDC **Authorization Code Flow with PKCE (S256)**. Implicit flow and resource-owner password
  grant are not used by the Console.
- The backend is an OAuth2/OIDC resource server. It does not receive client secrets for the SPA and
  does not participate in the authorization-code exchange.
- The browser obtains access and refresh tokens from Keycloak. Access tokens are retained in memory;
  only transient OIDC state is stored in `sessionStorage`. Tokens are never written to
  `localStorage`, Zustand persistence, logs, HTML, or URLs.
- Logout uses RP-initiated logout and clears all in-memory auth and tenant state plus tenant-scoped
  query caches.

### Direct Access Grant isolation

The following boundaries are mandatory:

- Direct Access Grant (resource-owner password grant) is permitted **only** in the dedicated
  `enterprise-agent-os-test` realm and a dedicated test-only client.
- The normal development realm, the public SPA client, and any production realm/client MUST NOT enable
  direct access grants.
- Browser sign-in MUST use Authorization Code + PKCE only; direct grant is never a product login path.
- The test realm is imported only in an explicit test/CI profile and is never part of documented
  production deployment.
- Test passwords and client credentials are supplied only by a controlled test environment through
  ignored environment variables or CI secret storage; no test password is stored in the repository.
- Test identities, tenants, and data are isolated from development and production data.
- Test tokens are issued by a real Keycloak instance and must pass the same cryptographic validation as
  browser tokens; no locally forged acceptance tokens are permitted.
- Test client configuration must be reviewed so it cannot be enabled accidentally in production.

### Global identity and privacy boundary

- The canonical user key is the unique tuple `(oidc_issuer, oidc_subject)`; email is never used as an
  identity lookup or account-linking key.
- There is no JIT provisioning. An unknown or inactive local user receives HTTP 403 and no local record
  is created.
- Identity reads are confined to a dedicated Identity Repository boundary and authentication service;
  ordinary business handlers do not query the users table directly.
- No ordinary business API lists, searches, or looks up arbitrary users.
- Ordinary business responses do not include email addresses, OIDC issuer/subject values, or raw token
  claims.
- `users` is a global identity directory, not a tenant-owned table; it is never treated as
  tenant-isolated and is protected by least-privilege database access and API non-exposure.

### Locked dependency choices

- Frontend: `oidc-client-ts` 3.5.0 with `react-oidc-context` 3.3.1.
- Backend: `PyJWT[crypto]` 2.15.1 with `cryptography` 50.0.2 and the existing `httpx` client for JWKS.
- These dependency versions have been added and locked; no OIDC implementation may be started before
  Stage 2 approval. Installation proves dependency availability, not OIDC functional acceptance.

### Token validation

The backend MUST validate every protected request's bearer access token:

1. Require a syntactically valid JWS with a finite maximum token length.
2. Reject `alg=none` and algorithms outside the configured allowlist; default allowlist is `RS256`.
3. Resolve the signing key by `kid` from the trusted JWKS for the configured issuer.
4. Verify the cryptographic signature.
5. Match `iss` exactly against the configured trusted issuer.
6. Require `aud` to contain the configured API audience.
7. Require and validate `exp` and `iat`; validate `nbf` whenever it is present.
8. Apply a small configured clock skew, default 30 seconds.
9. Require `sub`; reject missing or malformed required claims.
10. Fail closed on an unavailable/malformed JWKS. A network error never converts into anonymous access.

Keycloak access tokens do not reliably carry `nbf`; the validator therefore enforces `nbf` when present
rather than requiring every issuer to emit it. This will be covered by an explicit test.

JWKS handling:

- fetch through HTTPS in non-development environments and with bounded timeouts;
- cache signing keys with an explicit TTL;
- on unknown `kid`, refresh once with throttling and a concurrency lock;
- expose metrics/logs without token material;
- do not follow untrusted redirects or accept a remote issuer supplied by the caller;
- verify that the configured issuer is exact and stable, including any Keycloak realm path.

### Local principal mapping

- Add unique identity fields to local users: `(oidc_issuer, oidc_subject)`.
- Resolve the local user only through the dedicated Identity Repository by both fields, never by email
  or preferred username.
- Do not automatically create users on first login (no JIT provisioning) in Phase 1-B.
- Do not link a new subject to an existing account by email.
- Inactive local users are denied.
- A valid token for an unknown local user receives `403` (`user_not_provisioned`), not a new user record.
- Production provisioning remains an explicit operational prerequisite outside this phase. A
  development-only provisioning script may create known test identities using real Keycloak Admin APIs
  and explicitly dev-only credentials.
- User email, issuer, subject, and raw claims are not exposed through ordinary business responses. The
  current-user endpoint returns only the authenticated user's minimal local profile and memberships.

### Errors and public routes

- Missing/invalid/expired token → `401` with an OAuth2 `WWW-Authenticate: Bearer` challenge. The
  response uses the existing API error envelope.
- Authenticated but not provisioned, inactive, or not authorized for a tenant → `403`.
- Unknown or cross-tenant resource → `404`, so resource existence is not disclosed.
- `/api/v1/health` and `/api/v1/health/ready` remain public. Keycloak availability does not change
  their existing public contract; JWKS outages cause protected-route failures, not anonymous access.
- All non-health API routes are protected by default, including new routes added to the protected
  router.
- OpenAPI documents the bearer security scheme.

### Keycloak configuration and secrets

- Realm/client JSON is version-controlled; credentials are not.
- Local Keycloak admin password, identity database password, and dev user passwords are generated into
  `.env` by bootstrap scripts and never printed/committed.
- Dev-only test accounts are clearly marked and must never be enabled in production deployment
  instructions.
- Keycloak admin API access is used only by bootstrap/test tooling.
- CORS must allow `Authorization` in addition to existing headers.
- The production Nginx CSP must include only the configured Keycloak origin in `connect-src`; local
  development uses an explicit localhost origin, never `*`.
- Access tokens, refresh tokens, authorization codes, and JWKS response bodies are never logged.

## Consequences

**Positive**

- A standards-based, enterprise-readable login flow with no bespoke password storage.
- The backend validates cryptographic identity and issuer/audience, not merely decoded claims.
- No default administrator, fake token, or autologin path is introduced.
- Keycloak-specific tenant claims or roles cannot become a second, conflicting authorization source.
- Token/key rotation is supportable through JWKS caching and refresh behavior.

**Negative**

- Adds Keycloak and an identity database to local operations and CI.
- Requires real Keycloak integration tests and browser login automation.
- Requires an explicit user-provisioning path in production before real users can log in.
- Memory-only token storage means a page reload may require a quick SSO round trip.
- Keycloak admin/dev credentials and realm drift need ongoing management.

## Alternatives considered

- **BFF with HttpOnly cookie sessions:** stronger browser token protection, but larger scope and not
  the requested OIDC resource-server architecture.
- **Keycloak JS adapter:** viable, but React integration and token lifetime handling are cleaner with
  `oidc-client-ts` + `react-oidc-context`.
- **Authlib for validation:** capable, but PyJWT is narrower for JWT verification and lets us own the
  async JWKS/cache policy explicitly.
- **JIT provisioning by verified email:** rejected because email is not a stable or proven identity
  link and would create an account-enumeration/ownership risk.
- **Trust decoded claims or client-supplied `user_id`:** rejected; both are unauthenticated identity.

## Stage 3 implementation notes

- Backend configuration uses `OIDC_ISSUER_URL`, `OIDC_AUDIENCE`, `OIDC_JWKS_URL`,
  `OIDC_CONTAINER_JWKS_URL`, `OIDC_ALLOWED_ALGORITHMS`, cache/cooldown, skew, and timeout settings.
- `app.core.jwt_validator` implements strict signature/claim/JWKS validation with explicit asymmetric
  algorithms and no token-controlled key URLs.
- `app.repositories.identity_repository` performs a four-column projection and exact
  `(oidc_issuer, oidc_subject)` lookup; no email input, no JIT, no user directory.
- `/api/v1/me` and the existing business routes are behind a default-protected router; health remains
  public.
- Real Keycloak tests use the test realm/direct client plus an explicit out-of-band local user
  provisioning script. A real Admin API key rotation was exercised against the local JWKS cache.
- The Console login/callback UI is **not** implemented in Stage 3. Playwright uses a test-only bearer
  token injected by the test harness; it must not be described as a product login implementation.
- Tenant membership/RBAC, RLS integration, and Agent persistence remain later phases.
