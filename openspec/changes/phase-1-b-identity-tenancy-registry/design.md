# Design — Phase 1-B Identity, Tenant Isolation & Persistent Agent Registry

**Change:** `phase-1-b-identity-tenancy-registry`  
**Status:** Stage 2 database/Keycloak infrastructure implemented; application auth, RLS integration,
Agent Registry, and Console work remain pending
**Related:** [proposal.md](proposal.md) · [Phase 1-B audit](../../../docs/PHASE-1B-AUDIT.md) ·
[ADR-0007](../../../docs/ADR/0007-oidc-identity.md) ·
[ADR-0008](../../../docs/ADR/0008-tenant-isolation-and-rls.md) ·
[ADR-0009](../../../docs/ADR/0009-persistent-agent-registry.md)

## Context

Phase 1-A is frozen. Its implementation is useful but not safe to extend without changes:

- all non-health routes are anonymous;
- tenant context is a client-supplied UUID and is unused;
- API and Alembic share a PostgreSQL superuser with `BYPASSRLS`;
- RLS exists only on `tenant_memberships` and is bypassed;
- Agents are a read-only JSON seed;
- the Console has no auth, tenant, user menu, or CRUD;
- the existing tests do not exercise Keycloak, the application DB role, RLS, or writes.

Phase 1-A source files are not edited as part of planning. The new durable OpenSpec capabilities define
the target behavior. This design explains how the currently observed behavior is replaced.

## Goals / Non-Goals

### Goals

- Real Keycloak OIDC Authorization Code + PKCE login in the Console.
- Strict backend JWT verification and local `(issuer, subject)` principal mapping.
- A global identity directory with an isolated Identity Repository, no user discovery API, and minimal
  identity data in responses.
- No JIT provisioning and no identity inference from email or request data.
- Server-verified tenant membership and tenant-local roles.
- Separate migration/bootstrap and least-privileged application database roles.
- Effective, tested PostgreSQL RLS with transaction-local context and membership-bound policies.
- Pool reuse and rollback safety proven with real PostgreSQL.
- Persistent tenant-scoped Agent Registry with CRUD, archive-first lifecycle, restore, configuration,
  pagination, filtering, and role checks.
- An append-only Agent lifecycle journal recording actor, time, reason, and request ID without claiming
  Phase 1-C audit evidence.
- Console login, user menu, tenant context, Agent management, and protected routing using real APIs.
- Real Keycloak, PostgreSQL, and browser tests in local/CI flows.

### Non-Goals

Agent Runtime, MCP Gateway, real tool execution, LangGraph/multi-agent orchestration, OPA Policy Center,
approval engine, runs/traces, audit evidence chain, OpenTelemetry, FinOps, Kubernetes, tenant membership
administration UI, production IdP hardening, and production user self-service lifecycle.

## Decisions

### 1. Identity provider and browser flow

- **Keycloak 26.8.1** (latest stable observed during audit; pin the image digest at implementation) with
  a dedicated PostgreSQL 16 service, separate from the application database.
- Local Keycloak uses the Quarkus distribution in dev mode with realm import; this is a local
  development topology, not a production hosting guide.
- Two realms:
  - `enterprise-agent-os` for browser/dev login using the public SPA client
    `enterprise-agent-os-console`;
  - `enterprise-agent-os-test` for backend automated security tests, with test-only clients/users and
    no production use.
- Main SPA client:
  - public client, no client secret;
  - standard flow only;
  - PKCE `S256`;
  - redirect URIs for the documented Console origins;
  - web origins restricted to the Console;
  - API audience mapper for `enterprise-agent-os-api`;
  - direct access grants disabled.
- Test realm may enable a test-only direct-access client to obtain real Keycloak-signed tokens for
  backend API tests. It is never exposed in the dev/production Console realm. Browser E2E always uses
  the real Authorization Code flow.
- Direct Access Grant isolation is mandatory: direct grant is enabled only on the dedicated test realm
  and test client; the development realm and public SPA client disable it; test credentials come only
  from ignored environment values or CI secret storage, never the repository; test identities and data
  are isolated from development/production; browser login is always Authorization Code + PKCE.
- Frontend dependencies `oidc-client-ts` 3.5.0 and `react-oidc-context` 3.3.1 are installed and locked
  in Stage 1. This proves availability/locking only; no OIDC implementation is present yet.
- The callback is handled by the Console and the authenticated access token is supplied to API requests
  in the `Authorization` header. Tokens remain in memory; only transient OIDC transaction state is
  written to `sessionStorage`. No token is persisted in Zustand or `localStorage`.

### 2. Backend token validation and principal resolution

Add a dedicated identity module under `backend/app` that exposes:

```text
JWT validator
  ├─ strict bearer parsing
  ├─ configured algorithm allowlist
  ├─ signature verification with trusted JWKS
  ├─ exact issuer and required audience checks
  ├─ exp / iat required, nbf enforced when present
  ├─ bounded clock skew
  └─ structured 401 / 503 errors

Principal resolver
  ├─ principal claims (issuer and subject; no email-based identity)
  ├─ IdentityRepository lookup by exact (issuer, subject)
  ├─ active-user check
  └─ 403 user_not_provisioned when absent/inactive (no JIT)
```

- The Identity Repository is the only boundary permitted to resolve a federated identity. Business
  routes must not query `users` directly and must not look users up by email.
- No ordinary business API lists or searches users.
- Ordinary responses must not include another user's email, OIDC issuer/subject, or raw token claims.
  The `/me` response contains only the current local principal's minimal profile and verified
  memberships; Agent `created_by` exposes only the minimum local display identity.
- Use `PyJWT[crypto]` 2.15.1 with `cryptography` 50.0.2 and the existing async `httpx` dependency. These
  are installed and locked in Stage 1; the validator implementation belongs to a later stage.
- Fetch JWKS asynchronously; cache by `kid`; refresh once on unknown `kid` with a concurrency lock and
  cooldown; bound response size, timeouts, and redirects.
- Reject decode-only flows, `none`, HMAC algorithms, and any algorithm not in allowed configuration.
- Required claim policy: `iss`, `aud`, `exp`, `iat`, `sub`; verify `nbf` when supplied. Keycloak does
  not reliably emit `nbf`, so absence is allowed, but a present future `nbf` is fatal.
- Validate the token before any user/database lookup.
- Do not log token contents. Safe security logs may include request ID, issuer, local user ID, tenant
  ID, reason code, and timing; never the token or raw claims.

Proposed environment settings:

```text
OIDC_ISSUER=http://localhost:8180/realms/enterprise-agent-os
OIDC_AUDIENCE=enterprise-agent-os-api
OIDC_JWKS_URI=http://localhost:8180/realms/enterprise-agent-os/protocol/openid-connect/certs
OIDC_ALGORITHMS=RS256
OIDC_CLOCK_SKEW_SECONDS=30
OIDC_JWKS_CACHE_SECONDS=300
OIDC_JWKS_REFRESH_COOLDOWN_SECONDS=30
OIDC_HTTP_TIMEOUT_SECONDS=5
```

The JWKS URI is intentionally separate from issuer so a containerized API can fetch via the Compose
network while `iss` remains the browser-visible Keycloak URL.

### 3. Local identity model and migration

Modify `users`:

- add `oidc_issuer` and `oidc_subject`;
- add `UNIQUE(oidc_issuer, oidc_subject)` (partial unique for legacy null rows if required by the
  migration strategy);
- add a check that both are either null or non-null;
- remove the global unique constraint on email; email remains metadata and is not an auth key;
- retain UUID PK, display name, active flag, and timestamps.

No existing user is invented or backfilled. Phase 1-A has zero rows in the audited local DB; the
migration must nevertheless fail-safe on non-empty databases rather than link identities by email. Users
without OIDC issuer/subject cannot authenticate after Phase 1-B.

`users` is a global identity directory, not a tenant-owned table. It has no tenant RLS and no public
directory API. The app role receives `SELECT` only; identity reads go exclusively through the Identity
Repository for authentication and the minimum display joins required by Agent responses. The API must
never return another user's email, OIDC issuer/subject, or arbitrary claims; `/me` is self-scoped and
minimal.

Local provisioning is required before login. In development, a gated script uses the real Keycloak
Admin API to create/obtain dev/test users, then inserts matching local users and memberships through the
bootstrap DB role. Production user provisioning is an explicit operational follow-up; no JIT and no web
admin bootstrap path will be added.

Realm JSON contains no secrets. Passwords are generated into `.env` by bootstrap scripts and never
printed. A local `.env` is augmented idempotently without overwriting existing values.

### 4. Authorization middleware and tenant access

Structure:

```text
public router:
  /health
  /health/ready

protected router (default-deny for any new route):
  /me
  /agents...
```

- Authentication dependency:
  - validates bearer token;
  - resolves a local active user through IdentityRepository;
  - produces `Principal` without email/OIDC subject exposure in business responses.
- Tenant dependency (only on tenant-scoped routes):
  - reads the optional `X-Tenant-ID` selection;
  - rejects missing/malformed selection before tenant querying;
  - opens the request-scoped transaction;
  - sets `eaos.user_id` with `set_config(..., true)`;
  - queries membership for the selected tenant and current user;
  - rejects non-membership or inactive/suspended tenant;
  - sets `eaos.tenant_id` with `set_config(..., true)`;
  - yields a tenant-scoped unit of work.
- Services enforce tenant role capability after membership has been verified.
- No endpoint accepts `user_id`, `tenant_id`, or actor information as authority.
- Health routes remain public and unchanged.

Error mapping:

| Condition                                                 | Status / code                                      |
| --------------------------------------------------------- | -------------------------------------------------- |
| No bearer token                                           | `401 authentication_required` + `WWW-Authenticate` |
| Malformed/invalid signature/issuer/audience/expired token | `401 invalid_token`                                |
| JWKS unavailable and cannot verify                        | `503 identity_provider_unavailable`                |
| Valid token, unknown/inactive local user                  | `403 user_not_provisioned`                         |
| No/malformed tenant header on tenant route                | `400 tenant_selection_required`                    |
| User is not a tenant member                               | `403 tenant_access_denied`                         |
| Role lacks capability                                     | `403 role_required`                                |
| Agent absent or hidden by tenant RLS                      | `404 agent_not_found`                              |
| Duplicate tenant-unique slug                              | `409 agent_slug_conflict`                          |
| Illegal lifecycle transition                              | `409 invalid_status_transition`                    |
| Missing/invalid archive or restore reason                 | `422 validation_error`                             |

All errors use the existing `ApiEnvelope` error shape and request metadata.

### 5. Database roles, RLS, and transaction lifecycle

- Existing `eaos` remains the local bootstrap/migration role.
- Add `eaos_app` with `LOGIN`, `NOSUPERUSER`, `NOBYPASSRLS`, `NOCREATEDB`, `NOCREATEROLE`, no table
  ownership, no schema DDL, and no membership in `eaos`.
- Grant app role:
  - `CONNECT` on the application database;
  - `USAGE` on schema `public`;
  - `SELECT` on `users`, `tenants`, `tenant_memberships`;
  - `SELECT`, `INSERT`, `UPDATE` on `agents`;
  - `SELECT`, `INSERT` on `agent_lifecycle_events`; no `UPDATE`/`DELETE`;
  - no access to `alembic_version`.
- API runtime uses only app credentials. Migrations execute as `eaos` through an explicit migration
  step/service; remove the auto-migration line from the API entrypoint.
- Existing local volumes must be upgraded in place; no volume drop is part of normal bootstrap.
- Role creation is idempotent:
  - fresh database: PostgreSQL init/bootstrap script;
  - existing database: explicit PowerShell/admin SQL step using environment-supplied passwords;
  - passwords never committed or printed.
- Force RLS and add policies as detailed in ADR-0008:
  - membership self-read under `eaos.user_id`;
  - tenant membership read under user context (non-recursive cross-table predicate);
  - Agent all-operations isolation requires both the `eaos.tenant_id` GUC and a current-user membership
    in that tenant;
  - Agent lifecycle events use the same tenant+membership boundary and are append-only;
  - missing/wrong/mismatched context defaults to deny.
- Every protected request owns one transaction. Use parameterized `set_config(..., true)`. Commit on
  success, roll back on any exception. Do not use session-level `SET`.
- Ensure the transaction finalizer cannot leave a context-bearing connection in the pool.
- Tenant append/write operations set tenant IDs server-side only.

RLS does not enforce user roles; role checks are service-level after the membership query. It does
enforce tenant row boundaries and the current-user membership binding. The trust boundary is documented
in ADR-0008.

**GUC/RLS security boundary:** `eaos.user_id` and `eaos.tenant_id` are application-controlled values.
A compromised application credential or arbitrary SQL execution capability can set another real
user/tenant pair. The design uses RLS as defense-in-depth and default-deny, and cannot claim protection
against arbitrary application-layer compromise. Database credentials must remain minimally scoped,
secret, and network-restricted; app-layer identity, membership, and role checks remain mandatory.

### 6. Role model

The approved membership roles are exactly `owner`, `admin`, `operator`, `auditor`, and `viewer`.
Legacy `member` rows migrate to `operator`. The exact permission matrix is defined by ADR-0011 and
`backend/app/core/rbac.py`; RBAC is enforced after the verified TenantContext.

| Permission             | Owner | Admin | Operator | Auditor | Viewer |
| ---------------------- | ----- | ----- | -------- | ------- | ------ |
| agent:read             | yes   | yes   | yes      | yes     | yes    |
| agent:create           | yes   | yes   | yes      | no      | no     |
| agent:update           | yes   | yes   | yes      | no      | no     |
| agent:activate         | yes   | yes   | no       | no      | no     |
| agent:disable          | yes   | yes   | no       | no      | no     |
| agent:archive          | yes   | yes   | no       | no      | no     |
| agent:restore          | yes   | yes   | no       | no      | no     |
| audit:read             | yes   | yes   | no       | yes     | no     |
| member:read            | yes   | yes   | no       | yes     | no     |
| member:manage          | yes   | yes   | no       | no      | no     |
| tenant:settings:manage | yes   | no    | no       | no      | no     |

JWT custom roles are not an authorization source. No client role or user ID can replace the verified
TenantContext. Unknown roles/permissions and missing context default to deny. `member:manage` is a
permission definition only; no Membership write API exists. Agent permissions are policy definitions
only; Agent persistence remains later work. No dynamic role administration exists. `agent:activate` is
a dedicated Owner/Admin permission, not an alias of `agent:update`; Operator activation is denied.

### 7. Agent Registry

Persistence and API are defined in ADR-0009 and the `agent-registry` spec. Design highlights:

- UUID `id`; tenant-unique immutable and permanently reserved `slug`- tenant-owned rows with RLS;
- current configuration stored as validated JSONB; no `agent_versions` table in Phase 1-B;
- `revision` increments on metadata/config/lifecycle/archive/restore changes;
- statuses `draft`, `active`, `disabled`, `archived`;
- create always draft; Owner/Admin transitions; archived can be restored to draft by Owner/Admin;
- default delete is archival, requires Owner/Admin and a reason, and is recorded with actor/time/reason/
  request ID in an append-only lifecycle journal;
- physical deletion is not exposed in Phase 1-B; future purge must be separately approved, Owner-only,
  archived-only, reference/retention-aware, and must preserve immutable tombstone history and slug
  reservation;
- an archived Agent does not release its slug;
- server-side pagination/filter/sort with allowlists;
- a tenant-scoped summary endpoint is future work; Stage 5.4 does not expose it;
- no seed manifest, no automatic import of illustrative seed records;
- remove the seed API fields and seed UI labels;
- Agent execution remains explicitly unavailable.

Proposed target modules:

```text
backend/app/
  api/routes/me.py
  api/routes/agents.py             # persistent registry
  api/dependencies/auth.py         # bearer + principal
  api/dependencies/tenant.py       # membership + tenant UoW
  core/oidc.py                     # JWT/JWKS validation
  domain/models.py                 # User identity, Agent, AgentLifecycleEvent
  domain/agent_policy.py           # lifecycle/role rules
  repositories/identity.py         # IdentityRepository: (issuer, subject) lookup only
  repositories/agents.py           # tenant-scoped queries
  services/identity.py
  services/agents.py
  schemas/identity.py
  schemas/agents.py

backend/migrations/versions/
  0002_phase_1b_identity.py
  0003_phase_1b_agent_registry.py
  0004_phase_1b_rls_and_grants.py
```

Migration ordering may adjust if RLS/grants must be coupled to table creation, but role provisioning
remains outside Alembic.

### 8. API contract

```text
GET    /api/v1/me
GET    /api/v1/me/tenants
GET    /api/v1/agents
POST   /api/v1/agents
GET    /api/v1/agents/{agent_id}
PATCH  /api/v1/agents/{agent_id}
POST   /api/v1/agents/{agent_id}/activate
POST   /api/v1/agents/{agent_id}/disable
POST   /api/v1/agents/{agent_id}/archive
POST   /api/v1/agents/{agent_id}/restore
GET    /api/v1/agents/{agent_id}/events
```

Contract points:

- `/me` requires auth but no tenant header; returns a minimal current local profile (no email, OIDC
  issuer, OIDC subject, or raw claims).
- `/me/tenants` requires auth but no tenant header; returns only the current user's active memberships
  in active tenants, with tenant id/slug/name and local role. It does not set or require
  `eaos.tenant_id`; existing user-scoped RLS and `eaos_app` grants enforce visibility.
- `/agents` and Agent subroutes require both bearer auth and a verified tenant selection.
- List uses `page_size` (default 50, max 100), opaque `cursor` keyset pagination, and `status`,
  `risk_level`, `agent_type` filters. Stable order is `(created_at, id)` descending.
- Detail uses UUID path validation.
- Create request: required `slug`, `name`, `description`, `agent_type`, `risk_level`, `config`.
- Update request: allowed metadata/config fields only; slug, tenant, creator, ID, status excluded.
- Mutations require exactly one strong `If-Match: "agent-r{revision}"`; missing returns 428, malformed
  returns 400, stale revision returns 412 with the current visible revision/ETag.
- Lifecycle routes are activate/disable/archive/restore; archive and restore require a reason.
- `GET /events` requires `audit:read`; Agent create/update lifecycle requires their specific permission.
- No physical purge endpoint exists in Phase 1-B.
- Summary counts remain future work; Stage 5.4 does not expose `/agents/summary`.
- Agent responses no longer include `source`, `read_only`, or seed notices. `created_by`/`updated_by`
  are UUID fields from the persisted row.
- The existing response envelope and server-generated request-ID behavior are preserved.

### 9. Console architecture

Proposed route structure:

```text
public:
  /login
  /auth/callback
  /auth/signed-out

protected (inside AppShell):
  /
  /agents
  /agents/new
  /agents/:agentId
  /agents/:agentId/edit
  /tools, /policies, /runs, /approvals, /audit, /settings
  /no-access (authenticated but no tenant/capability)
```

- `AuthProvider` bootstraps OIDC, handles callback, refresh, 401-driven reauthentication, and logout.
- A protected-route wrapper redirects unauthenticated visitors to `/login` with a safe return path.
- Login page uses the established Apple-white visual language and a single “Sign in with Keycloak”
  action. It does not create users or passwords.
- Topbar replaces the “No auth” badge with a real user menu and tenant selector; it uses verified
  `/me` and `/me/tenants` data only. The user menu displays only minimal local profile fields and never
  exposes another user's email or OIDC identity metadata.
- Tenant selection is a non-authoritative UI choice. Every API request includes `X-Tenant-ID`; the
  backend validates it.
- API client gains:
  - a token accessor and tenant selection accessor;
  - `Authorization` and `X-Tenant-ID` headers;
  - POST/PATCH/DELETE support;
  - strict Zod schemas for `/me`, Agent list/detail/summary;
  - centralized 401/403 handling.
- Query cache:
  - query keys include local user/tenant identity;
  - all tenant-scoped queries are invalidated/cleared on login, logout, user change, and tenant switch;
  - no seed or cross-tenant cached data remains after switching;
  - mutation success invalidates the correct tenant-scoped lists/summaries.
- UI authorization is reflective only. Buttons/forms may be hidden/disabled by role, but backend
  denies unauthorized operations.
- Agent pages:
  - list with server pagination/filtering/search and lifecycle badges;
  - create/edit using React Hook Form + Zod;
  - detail with declared tools metadata;
  - status transitions, archive, and restore actions restricted by role and requiring confirmation;
  - archive/restore require an explicit reason; there is no misleading physical-delete action;
  - no Run action or fabricated execution metrics;
  - proper loading/empty/error/no-access states.
- Remove `SeedInventoryNotice`, seed badges, seed labels, seed static tests, and other Phase 1-A
  read-only messaging for Agents.
- Tools & MCP, Policies, Runs & Traces, Approvals, and Audit remain explicitly not implemented.

### 10. Keycloak, Compose, and Nginx integration

Proposed services added to `docker-compose.yml`:

```text
keycloak-db     PostgreSQL 16, dedicated volume, no host port, internal network only
keycloak        Keycloak 26.8.1, dev mode, dependency on keycloak-db health,
                management health port, loopback 8180, profile "keycloak"
```

- Application PostgreSQL, Redis, and OPA are started by the existing scripts. Keycloak and its DB are
  opt-in through the `keycloak` profile; the test realm additionally requires the test overlay.
- Stage 2 verified the separate Keycloak DB and health endpoint. The base topology mounts no realm; the
  test realm is mounted only by `docker-compose.test.yml`.
- The API runtime switch to `eaos_app` remains gated on a successfully rebuilt API image and runtime
  verification; Stage 2 did not claim it when the Docker image build was blocked by the package CDN.
- The API source entrypoint no longer runs Alembic. Migrations are executed separately through
  `scripts/migrate.ps1` using the `eaos` bootstrap credential.
- When OIDC application support is added in Stage 3, the API dependency can be extended to wait for
  Keycloak health; Stage 2 did not add application JWKS behavior.
- Console container build receives Vite OIDC public configuration (issuer, client ID, redirect URLs).
  These are public values, not secrets.
- Nginx CSP `connect-src` must explicitly include the configured Keycloak public origin; no wildcard.
- API CORS adds `Authorization` while retaining existing allowed headers.
- Local `.env.example` gains non-secret placeholders for Keycloak, app DB role, and OIDC; bootstrap
  generates all secrets idempotently.
- Realm/client JSON is versioned. Dev/test user passwords and Keycloak admin credentials are generated
  locally and not committed.
- The test realm is enabled only in the test/CI Keycloak profile. Direct Access Grant is enabled only for
  its dedicated test client; it is disabled on the development/public SPA client. Test credentials come
  only from ignored environment values or CI secret storage, and test identities/data are isolated from
  development and production.
- Dev-only provisioning:
  1. start Keycloak and obtain admin token;
  2. create/verify dev users (owner, operator, auditor, viewer in tenant A; owner in tenant B; one
     provisioned-nowhere unknown-login test user);
  3. fetch their Keycloak subject IDs;
  4. insert local users (global directory) and tenant memberships through the bootstrap DB role;
  5. never run these secrets in production.
- The UI login uses the dev realm and real Authorization Code + PKCE. CI uses ephemeral generated
  passwords.
- No ordinary business API provides user listing/search; identity reads are confined to the Identity
  Repository and authentication flow.

### 11. Testing and CI

Test layers:

**Unit/service**

- JWT error mapping and tenant role policy using isolated tests; these do not satisfy real OIDC
  acceptance.
- Agent lifecycle/role/slug validation.
- API envelope and validation errors.

**Real PostgreSQL integration**

- migration/bootstrap role applies migrations; app role is verified non-superuser/no BYPASSRLS/no owner.
- RLS for tenant A/B reads/writes/archive/restore; missing user GUC; missing tenant GUC; wrong tenant GUC;
  mismatched user/tenant GUC; `/me` isolation.
- pool_size=1 sequential A → none → B and concurrent A/B tests prove transaction cleanup and no crosstalk.
- exception rollback followed by connection reuse proves both GUCs are cleared.
- Agent CRUD, archive/restore, lifecycle journal, pagination, filters, uniqueness, transitions, role
  checks.
- User responses/API routes are checked for no user directory, email, issuer/subject, or claim leakage.
- Tests use actual Postgres connections and actual app role; SQLite is not accepted for these claims.

**Real Keycloak OIDC integration**

- use the dedicated test realm and test client and actual Keycloak-signed tokens;
- valid token accepted;
- tampered signature rejected;
- expired token rejected (short-lived test client or controlled token lifetime);
- wrong issuer (dev/other realm token) rejected;
- wrong audience (client without API mapper) rejected;
- unknown Keycloak user denied with no local row;
- JWKS rotation via Admin API followed by successful key refresh;
- no fake JWKS-only acceptance;
- direct grant is enabled only for the test realm/client; the dev/production SPA client is verified to
  have direct grant disabled, and all browser login uses Authorization Code + PKCE;
- database fixtures are provisioned through the bootstrap role; API requests use the app role.

**Playwright E2E**

- real Keycloak login for owner/operator/auditor/viewer;
- protected route redirect and no-access behavior;
- tenant selector and cache isolation;
- create/edit/status/archive/restore Agents with real persistence and required reasons;
- role-based UI and API-denied operations;
- expired/cleared session behavior to the extent deterministic with a real provider;
- screenshots of login, authenticated Overview, tenant-scoped Agents, create/edit/detail, archive/restore;
- seed data and seed labels are absent.

**CI**

- Prettier, ESLint, TypeScript strict, Vitest, build.
- Ruff, unit pytest.
- PostgreSQL integration with both roles.
- Keycloak OIDC integration with generated credentials.
- Playwright full stack + real Keycloak.
- Upload logs/screenshots/test reports.
- Do not claim remote GitHub CI success until actually observed.

## Risks / Trade-offs

| Risk                                 | Mitigation                                                                                                               |
| ------------------------------------ | ------------------------------------------------------------------------------------------------------------------------ |
| Keycloak bootstrap/health complexity | Compose healthcheck, explicit readiness wait, pinned image, scripted realm/user provisioning, failure logs               |
| Brute-force/JWKS fetch abuse         | Cache, TTL, refresh cooldown, bounded timeouts/response size                                                             |
| Token theft via XSS                  | Access token in memory only, strict CSP, no token persistence in localStorage/Zustand                                    |
| Session loss on reload               | Keycloak SSO + short redirect/reauthentication; documented UX trade-off                                                  |
| RLS context leakage                  | Transaction-local `set_config`, per-request transaction, pool-size-1, concurrent A/B, and rollback tests                 |
| GUC spoofing by compromised app      | Documented as out of RLS protection; least-privilege credentials, secret/network controls, app-layer checks              |
| Wrong user/tenant pair               | Agent RLS requires both tenant GUC and current-user membership; explicit direct-SQL negative test                        |
| Lifecycle/archive history loss       | Archive-first deletes, immutable lifecycle journal, permanent slug reservation, deferred physical purge                  |
| Role overreach                       | Explicit capability matrix, server-side authorization, negative tests                                                    |
| Seed/API contract break              | Coordinated backend/client/UI/E2E update; no compatibility endpoint serving seed data                                    |
| Existing local volumes               | Idempotent role/env bootstrap and migrations; never drop volumes in normal upgrade                                       |
| Local dev users look like a backdoor | Dev-only generated identities, real Keycloak auth, no API bypass, explicit production provisioning gap                   |
| Direct Grant test leakage            | Test-only realm/client; dev/prod clients disabled; env/CI-only secrets; browser always code+PKCE                         |
| Missing `nbf` in Keycloak tokens     | Enforce when present; require exp/iat/iss/aud; test with actual Keycloak                                                 |
| Huge E2E surface                     | Layer unit, real Postgres, Keycloak integration, and focused browser journeys                                            |
| Keycloak DB resource use             | Dedicated Postgres service and volume; documented local resource expectations                                            |
| Host port 8080 occupied              | Confirmed conflict with `stunnel.exe`; Stage 2 must choose an approved Keycloak port or resolve ownership before startup |

## Migration Plan

1. **Stage 1 gate.** Stage 1 audit/reconciliation/dependency locking is complete. Stage 2 was approved
   for database security and Keycloak infrastructure; broader application work remains gated.
2. **Preflight.** Back up the local database volume; record current role/schema/head and seeded state.
3. **Add credentials and Compose services.** Generate new local secrets additively; create
   `keycloak-db` and `keycloak`; leave existing volumes untouched. The approved host port is 8180.
4. **Provision `eaos_app`.** Run idempotent admin SQL/bootstrap script; verify role attributes and
   ownership restrictions.
5. **Add OIDC identity migration.** Stage 2 adds only `oidc_issuer`, `oidc_subject`, and their unique
   pair, then adds `0003_oidc_pair_constraint` for complete pair integrity. Email-constraint migration,
   IdentityRepository, and token validation remain Stage 3 work.
6. **Add Agent Registry migrations and RLS/grants.** Add Agents, archive fields, the append-only
   lifecycle journal, RLS policies with tenant+membership checks, grants, and indexes. Apply through
   `eaos` bootstrap credentials.
7. **Migrate runtime wiring.** Introduce JWT/principal/auth dependencies, Identity Repository, tenant
   UoW, `/me`, persistent Agent repository/service/routes, archive/restore, lifecycle journal, and
   401/403 errors. Remove seed startup wiring after the replacement tests exist.
8. **Bootstrap Keycloak identities.** Import realm configuration, generate dev/test users via Admin API,
   provision matching local users/memberships through a dev-only gated script.
9. **Switch Console.** Add OIDC provider, protected routes, login/tenant/user context, new API client
   headers, new Agent screens; remove seed labels/paths and add archive/restore UI.
10. **Update tests and CI.** Replace seed tests with database/Keycloak/UI coverage; add real-service
    jobs; prove RLS, identity privacy, archive/journal, and pool behavior.
11. **Verify end-to-end.** Execute all quality gates, log actual results, capture screenshots, and
    produce `docs/PHASE-1B-IMPLEMENTATION-REPORT.md` and
    `docs/PHASE-1B-SECURITY-VERIFICATION.md`.
12. **Rollback.** Stop API/Console, revert application image, run Alembic downgrade as bootstrap role,
    preserve the database volume, and do not claim data rollback for records created after the phase
    unless a backup was restored. Keycloak test data and app users are separate concerns.

## Stage 2 Entry Gate

Stage 2 may start only after architecture review confirms the following:

1. Keycloak 26.8.1 + dedicated Keycloak PostgreSQL 16 topology; two realms for dev login and automated
   security tests; host port conflict resolved.
2. Local users are provisioned out-of-band; no JIT creation, no email-based linking, unknown users are
   denied; users remain a non-tenant global directory behind the Identity Repository with no business
   user-directory API or email/identity leakage.
3. Existing bootstrap DB role remains migration/admin only; new `eaos_app` is the API runtime role.
4. Client-supplied `X-Tenant-ID` is a selector only; server membership is authoritative.
5. Role migration to owner/admin/operator/auditor/viewer; permission enforcement follows ADR-0011.
6. Agent contract: UUID ID + tenant-unique permanent slug, lifecycle
   `draft/active/disabled/archived`, archive-first delete, Owner/Admin restore, append-only lifecycle
   journal, no physical purge API, typed JSON configuration, no `agent_versions` table in Phase 1-B.
7. RLS requires both validated tenant context and current-user membership; the documented GUC trust
   boundary is accepted.
8. No automatic import of the six illustrative seed Agents; the persistent registry starts from real
   data created via the API/tests.
9. Automated backend OIDC tests use real Keycloak tokens; a test-only realm/client may use Direct Access
   Grant with isolated credentials, while all browser flows use Authorization Code + PKCE.
10. Freeze protection: no pre-existing Phase 1-A spec, docs, or source files are overwritten during the
    Stage 1 planning step; implementation preserves unrelated frozen files and adds new artifacts.
