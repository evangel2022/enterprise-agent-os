# Phase 1-B Stage 3 — Architecture Review

- **Project:** Enterprise Agent OS
- **Base HEAD:** `b800bd303f43a55742cb595cf5875039b273ac84`
- **Review date:** 2026-11-05
- **Mode:** Read-only review before implementation
- **Stage 2 status:** Accepted
- **Database role:** `eaos_app` (least privilege)

## 1. Current Authentication Architecture

There is no application authentication at this HEAD.

- `app.main` mounts `api_router` with `health` and `agents` routes.
- No middleware or dependency validates an `Authorization` header.
- No OIDC/JWT package is imported by application code.
- All business routes are anonymous.
- The Console fetches `/api/v1/agents` anonymously.
- Health and readiness are public.

The Stage 2 Keycloak test realm exists only as infrastructure; it does not authorize any API route.
`README.md`, `docs/DEVELOPMENT.md`, and `docs/ARCHITECTURE.md` explicitly state that application OIDC
is not implemented.

## 2. Database Connection and Session Lifecycle

Actual code:

- `app.core.config.Settings` loads the root `.env`.
- `app.main.lifespan` calls `build_engine(settings)` and `build_session_factory(engine)`, storing both on
  `app.state`, and disposes the engine on shutdown.
- `app.core.database.get_db_session` is an async request-scoped dependency that creates an
  `AsyncSession`; it is currently unused by any route.
- `build_engine` uses `postgresql+asyncpg`, `pool_pre_ping`, bounded pool size and timeout.
- The API runtime connection is configured from `APP_DB_USER` / `APP_DB_PASSWORD`, which resolve to
  `eaos_app` in Compose.

## 3. Current User Model

Actual `app.domain.models.User`:

| Field                       | Type        | Nullability      |
| --------------------------- | ----------- | ---------------- |
| `id`                        | UUID        | primary key      |
| `email`                     | String(320) | not null, unique |
| `display_name`              | String(200) | not null         |
| `is_active`                 | Boolean     | not null         |
| `oidc_issuer`               | String(255) | nullable         |
| `oidc_subject`              | String(255) | nullable         |
| `created_at` / `updated_at` | timestamptz | not null         |

Constraints:

- `uq_users_oidc_identity` on `(oidc_issuer, oidc_subject)`;
- `ck_users_oidc_identity_pair` requires both fields to be NULL or both to be non-NULL.

The model has a full ORM entity, so selecting `User` would load all columns, including denied columns.
The new repository must use an explicit column projection.

## 4. Users Column Privileges

Actual Stage 2 database state:

- `eaos_app` is non-superuser, no BYPASSRLS, no inherit, not a member of `eaos`.
- `has_table_privilege('eaos_app', 'users', 'SELECT')` is false.
- Allowed column SELECT: `id`, `oidc_issuer`, `oidc_subject`, `is_active`.
- `email` and `display_name` are denied.
- The application role has no DDL and no writes to users.
- No new migration is required for Stage 3: both identity columns and the pair/unique constraints exist.

## 5. FastAPI Dependency Structure

Actual code:

- `app.api.deps` provides `get_health_service` and `get_agents_service` from `request.app.state`.
- Routes directly use `Depends(get_*_service)`.
- `app.api.router.api_router` includes `health.router` and `agents.router` without a global dependency.
- `app.core.errors.AppError` supports status/code/message/details, but has no headers field; the exception
  handler cannot currently emit a custom `WWW-Authenticate` challenge.
- `app.core.middleware` adds request IDs and safe response headers; it does not authenticate.
- `app.core.tenancy.resolve_tenant_context` is a reserved header-based object and is not authentication.

## 6. OIDC Configuration State

`app.core.config.Settings` has no OIDC/JWT fields. `.env.example` and `docker-compose.yml` have no
`OIDC_*` or `AUTHORIZATION` CORS configuration. The API container currently receives only database,
Redis, OPA, readiness, and CORS settings.

Dependencies already locked and available:

- `pyjwt[crypto]==2.15.1`
- `cryptography==50.0.2`
- `httpx==0.28.1`

No new dependency is required.

## 7. Keycloak Realm/Client State

Checked-in test realm:

- Realm: `enterprise-agent-os-test`
- Public direct client: `enterprise-agent-os-test-direct`; Direct Access Grant enabled; standard flow
  disabled; API audience mapper.
- Public SPA client: `enterprise-agent-os-console-test`; Authorization Code + PKCE only; Direct Access
  Grant disabled; API audience mapper.
- Realm `users` array is empty; test identity provisioning is done by the real Admin API script.
- Dev Keycloak port is 8180; clean-volume Keycloak port is 18180.
- Test realm changes are applied only via `docker-compose.test.yml`/explicit Keycloak test setup.

## 8. Test Structure

Actual backend tests:

- `tests/conftest.py`: `TestClient` plus SQLite async session fixtures; environment values set before app
  import.
- `tests/test_agents.py`: anonymous agent route tests.
- `tests/test_health.py`: public health tests.
- `tests/test_tenancy.py`: SQLite repository and tenancy service tests.
- No OIDC, JWT, cookie, bearer, or identity repository tests exist.
- No network JWKS test harness exists.
- The Console Playwright behavior suite currently accesses agents anonymously.

## 9. Recommended File Changes

| File                                              | Change                                                              |
| ------------------------------------------------- | ------------------------------------------------------------------- |
| `backend/app/core/config.py`                      | Add OIDC settings, validation, derived properties                   |
| `backend/app/core/jwt_validator.py`               | New strict JWT/JWKS validator and error types                       |
| `backend/app/repositories/identity_repository.py` | New projected identity lookup DTO/repository                        |
| `backend/app/core/security.py`                    | New principal, bearer parsing, authentication dependency            |
| `backend/app/api/deps.py`                         | Re-export auth dependencies                                         |
| `backend/app/api/router.py`                       | Public health router + protected business router                    |
| `backend/app/api/routes/me.py`                    | New protected `GET /me`                                             |
| `backend/app/schemas/me.py`                       | Minimal current-user response schema                                |
| `backend/app/main.py`                             | Instantiate validator/JWKS cache; allow `Authorization` CORS header |
| `backend/app/core/errors.py`                      | Allow safe auth challenge headers                                   |
| `.env.example`, `docker-compose.yml`              | OIDC configuration and CORS header                                  |
| `backend/tests/...`                               | JWT, JWKS, identity, API auth; update existing agent tests          |
| `docs/` and OpenSpec                              | Implementation/security docs and real task status                   |

No new migration is planned. If implementation proves a schema change is necessary, stop first.

## 10. Risks and Compatibility Constraints

1. **Projection risk:** `select(User)` would read denied columns; use explicit columns.
2. **Anonymous route break:** protecting `agents` breaks existing anonymous backend tests and the
   current Console. Tests must use an authenticated principal; the Console auth flow is not part of this
   backend implementation and must not be faked with a production bypass.
3. **Configuration absence:** a missing OIDC issuer/audience/JWKS URL must fail protected routes closed,
   not become anonymous access. Health must remain public.
4. **JWKS network safety:** never follow an attacker-controlled `jku`/`x5u`; only fetch the configured
   JWKS URL, with timeout and cache/refresh controls.
5. **Provider unavailable:** a JWKS outage must not turn a failed validation into success.
6. **Algorithm confusion:** reject `none`, symmetric algorithms, and unlisted algorithms before key
   selection.
7. **Error distinction:** 401 for token/credential failures; 403 for valid identity with missing or
   inactive local user; include a bearer challenge.
8. **No JIT/email linking:** identity lookup must be exactly `(issuer, subject)`; do not add a user-list
   or search endpoint.
9. **Keycloak test realm:** Direct Grant is test-only; never make it a product login path.
10. **Console regression:** if agents become protected, Playwright needs an explicit test-only token
    injection or a documented `NOT RUN`; no application auth bypass may be introduced.

**Implementation is blocked from any database-permission expansion or migration change.** Proceed with
code and tests using the existing schema/grants.
