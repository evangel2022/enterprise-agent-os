# Tasks — Phase 1-B Identity, Tenant Isolation & Persistent Agent Registry

> Stage 1 and Stage 2 Closure work are recorded in the Stage reports. Stage 2 database, Keycloak,
> API-runtime, clean-volume, and OIDC-constraint gates are verified. Stage 3 backend OIDC/JWT
> authentication, IdentityRepository, protected routes, and `/me` are implemented and tested; Console
> login, tenant/RLS, and Agent persistence remain future work. Local user provisioning (2.6b) is still
> outside the normal login path; Stage 3 uses an explicit test-only provisioning script. Every checked
> task cites observable evidence; planning artifacts are never presented as implemented code.

## 1. Approval, Baseline, and Dependency Lock

- [x] 1.1 Obtain explicit user approval for the architecture, role matrix, Keycloak topology, Agent
      contract, no-JIT identity policy, and test strategy; record the approval date in the change; verify
      no implementation files were modified before approval. Evidence: user Stage 1 authorization dated
      2026-11-05; clean baseline at Git `060755c`; `evidence/stage-1/git-baseline.txt` and
      `STAGE-1-BASELINE-REPORT.md`.
- [x] 1.2 Back up the current local PostgreSQL volume and record pre-upgrade evidence (Alembic head,
      role attributes, table owners, RLS flags, row counts); verify a restore path exists before any
      destructive operation. Evidence: `STAGE-2-DATABASE-BACKUP-AND-RECOVERY.md`,
      `evidence/stage-2/backup-metadata.txt`, `restore-verify.log`, and `restore-rowcounts.log`.
- [x] 1.3 Verify and lock new dependencies: Keycloak 26.8.1 image digest, `pyjwt[crypto]` 2.15.1,
      `cryptography` 50.0.2, `oidc-client-ts` 3.5.0, `react-oidc-context` 3.3.1; run frozen installs and
      record actual resolved versions. Evidence: `STAGE-1-DEPENDENCY-BASELINE.md`,
      `evidence/stage-1/dependency-add.log`, and `dependency-frozen-check.log`.
- [x] 1.4 Complete Stage 1 design reconciliation and baseline reports; verify no application business
      code, database schema, Keycloak realm, `eaos_app` role, OIDC behavior, RLS behavior, or Agent CRUD
      was implemented. Evidence: `STAGE-1-DESIGN-RECONCILIATION.md`,
      `STAGE-1-BASELINE-REPORT.md`, and `PHASE-1B-STAGE-1-IMPLEMENTATION-REPORT.md`.

## 2. Database Roles, Secrets, and Keycloak Infrastructure

- [x] 2.1 Extend `.env.example` and additive bootstrap secret generation for app DB credentials,
      Keycloak admin, Keycloak DB, and dev/test users; verify an existing `.env` is preserved, new values
      are added only when absent, and no secret is tracked by Git. Evidence:
      `STAGE-2-DB-ROLE-AND-GRANT-REPORT.md`, `evidence/stage-2/secrets-bootstrap.log`, and
      `public-inherited-grants.log`.
- [x] 2.2 Add idempotent PostgreSQL role provisioning for fresh and existing volumes: create `eaos_app`
      as login/non-superuser/no-BYPASSRLS, not a table/database owner, and not a member of the bootstrap
      role; verify live `pg_roles`, ownership, and `SET ROLE` attempts with actual SQL. Evidence:
      `infrastructure/postgres/roles/eaos_app.sql`, `evidence/stage-2/role-bootstrap.log`,
      `role-idempotency.log`, and `db-security-tests.log`.
- [x] 2.3a Split migration execution from the API runtime: remove Alembic from the API entrypoint and add
      a migration script using bootstrap credentials. Evidence: `apps/api/entrypoint.sh`,
      `scripts/migrate.ps1`, and `evidence/stage-2/migration-0002.log`.
- [x] 2.3b Switch the API container to `eaos_app` and verify runtime startup/readiness. Evidence:
      `STAGE-2-CLOSURE-RUNTIME-SECURITY-REPORT.md`,
      `evidence/stage-2-closure/api-runtime-identity-final.log`, `api-readiness-final.log`, and the
      clean-volume API logs. Actual `current_user/session_user` is `eaos_app/eaos_app`; health/readiness
      200; API `alembic current` denied.
- [x] 2.4 Add dedicated `keycloak-db` and Keycloak services pinned to
      `quay.io/keycloak/keycloak:26.8.1@sha256:3f3c5f8e03c614774b4bd9173b88391fefa4153bfc010d8012d59ad825377332`,
      with volumes, health checks, test-overlay realm mount, bounded resources, and startup dependencies;
      verify host port 8180 is free, the stunnel process on 8080 is untouched, and both services become
      healthy with the discovery endpoint reporting the configured issuer. Evidence:
      `STAGE-2-KEYCLOAK-INFRASTRUCTURE.md`, `keycloak-start.log`, `keycloak-health.log`, and
      `keycloak-infra-verification.log`.
- [x] 2.5 Add secret-free dev/test realm configuration with public test SPA client, API audience mapper,
      PKCE settings, redirect/web origins, test-only automation client/realm, and no production credentials;
      verify the test realm is imported only by the test overlay, Direct Access Grant is disabled on the
      test SPA client and enabled only on the dedicated test client, and no secret literals exist in
      tracked files. Evidence: `infrastructure/keycloak/realms/enterprise-agent-os-test-realm.json`,
      `docker-compose.test.yml`, and `keycloak-realm-client-tests.log`.
- [x] 2.6a Add a gated test identity provisioning script that uses the real Keycloak Admin API to create
      the isolated test user and obtain a genuine Direct Access Grant token; verify credentials and
      subject IDs are generated/fetched, not hardcoded, and no test password enters Git. Evidence:
      `scripts/provision-keycloak-test.ps1` and `evidence/stage-2/keycloak-realm-client-tests.log`.
- [ ] 2.6b Provision matching local application users/memberships for the Keycloak test identities.
      Deferred: this belongs to the IdentityRepository/Stage 3 work; no local user rows were created.
- [x] 2.7 Update Windows bootstrap/dev scripts and Keycloak/role documentation; verify documented commands
      from a clean volume and from the existing Phase 1-A volume. Evidence:
      `STAGE-2-CLOSURE-CLEAN-VOLUME-REPORT.md`, `evidence/stage-2-closure/clean-volume-bootstrap.log`,
      `clean-volume-api.log`, and `clean-volume-keycloak-tests.log`.
- [x] 2.8 Add the owner-approved minimal OIDC identity columns migration: nullable `oidc_issuer`,
      `oidc_subject`, and unique `(oidc_issuer, oidc_subject)`; verify upgrade, downgrade, re-upgrade, and
      final head on real PostgreSQL. Evidence: `20261105_0002_oidc_identity_columns.py` and
      `evidence/stage-2/migration-0002.log`.
- [x] 2.9 Add the independent OIDC issuer/subject pair constraint migration
      `0003_oidc_pair_constraint`; verify both-null and both-set are allowed, one-sided mappings are
      rejected, duplicate pairs are rejected, and same-subject/different-issuer and
      same-issuer/different-subject are allowed. Evidence: `20261105_0003_oidc_pair_constraint.py`,
      `scripts/verify-oidc-constraint.ps1`, `evidence/stage-2-closure/migration-0003.log`, and
      `oidc-constraint-tests.log`.

## 3. Backend OIDC Authentication

- [x] 3.1 Add OIDC settings for issuer, audience, JWKS URI, allowed algorithms, clock skew, cache TTL,
      refresh cooldown, and HTTP timeouts, with production-safe validation; verify missing/insecure
      required configuration fails closed in tests. Evidence: `backend/app/core/config.py`,
      `backend/tests/test_config.py`, and `evidence/stage-3/openspec.log`.
- [x] 3.2 Implement a strict JWT validator with signature/algorithm/issuer/audience/time/JWKS behavior;
      verify tests cover valid, invalid signature, expired, wrong issuer, wrong audience, future `nbf`,
      unavailable JWKS, and decode-only rejection. Evidence: `backend/app/core/jwt_validator.py` and
      `backend/tests/test_jwt.py` (valid, cache, rotation, signature, time, algorithm, key URL, JWKS
      outage cases).
- [x] 3.3 Use the Stage 2 OIDC identity columns/constraints plus a dedicated IdentityRepository lookup by
      `(issuer, subject)`; verify no JIT user creation, no email-based linking or lookup, no user-list/
      search API, unknown/inactive users are denied, and no full ORM user projection. Evidence:
      `backend/app/repositories/identity_repository.py`, `backend/tests/test_identity_repository.py`,
      migration `0002_oidc_identity_columns`/`0003_oidc_pair_constraint`, and real `/me` logs.
- [x] 3.4 Move business routes behind a default-protected API router; add bearer extraction, local
      principal resolution, `401` challenge headers, safe auth error mapping, and CORS `Authorization`
      support; verify health stays public and all other routes reject anonymous access. Evidence:
      `backend/app/api/router.py`, `backend/app/core/security.py`, `backend/app/main.py`, `test_me.py`,
      and `evidence/stage-3/verify-oidc-api.log`.
- [x] 3.5 Add `GET /api/v1/me` returning only the verified local principal's minimal `id`/`is_active`
      profile; verify no email, OIDC issuer/subject, raw claims, or tokens are returned, and document its
      contract. Membership lists are not added because Stage 3 does not grant tenant/membership access.
      Evidence: `backend/app/api/routes/me.py`, `backend/app/schemas/me.py`, `test_me.py`, and
      `docs/architecture/IDENTITY-AUTHENTICATION.md`.
- [x] 3.6 Build a real Keycloak integration suite for token validation and unknown-user behavior; verify
      tokens are obtained only from the dedicated test realm/client via isolated environment credentials,
      never locally mocked, Direct Access Grant is absent from the dev/production SPA client, and all
      listed OIDC scenarios execute. Evidence: `scripts/verify-oidc-api.ps1`,
      `evidence/stage-3/verify-oidc-api.log`, `clean-verify-oidc-api.log`, and
      `keycloak-provision.log`.
- [x] 3.7 Implement JWKS rotation/cache-refresh behavior and a real Keycloak key-rotation test using the
      Admin API; verify new keys are accepted without restart and stale/unknown keys fail safely.
      Evidence: `JwksCache` in `jwt_validator.py`, `test_jwt.py` cache/rotation cases, and
      `evidence/stage-3/key-rotation.log` (Admin API-added key, new token kid, `/me` 200, component
      cleanup 204).
- [x] 3.8 Update API auth documentation and `docs/ADR/0007-oidc-identity.md` with implementation facts;
      verify the documented issuer/audience/redirect settings match the checked-in realm and `.env.example`.
      Evidence: `docs/architecture/IDENTITY-AUTHENTICATION.md`, `docs/ADR/0007-oidc-identity.md`,
      `.env.example`, and `docker-compose.yml`.

## 4. Tenant Isolation and RLS

- [x] 4.1 Add the approved membership lifecycle (`active/suspended/revoked`, `revoked_at`,
      `revoked_by`), migrate legacy `member` rows to `operator`, add the five-role CHECK
      (`owner/admin/operator/auditor/viewer`), replace the full unique constraint with a partial
      `(tenant_id,user_id) WHERE status <> 'revoked'` index, and change the three membership FKs to
      `ON DELETE RESTRICT` so history is preserved. Evidence: `20261105_0004_membership_lifecycle_rbac.py`,
      `backend/app/domain/models.py`, and the disposable-database migration test in
      `evidence/stage-4/stage4-rls-console.log`.
- [x] 4.2 Replace the old `tenant_memberships_tenant_isolation` `FOR ALL` policy with a user-scoped
      SELECT policy and restrictive write-deny policies; enable/force tenant RLS with a
      membership-bound Tenant SELECT policy; revoke unexpected table/column access and grant only the
      approved column projections, preserving the four users columns. Evidence:
      `20261105_0005_tenant_rls_grants.py`, `evidence/stage-4/stage4-rls-console.log`,
      `evidence/stage-4/dev-migration-0004-0005.log`, and `evidence/stage-4/dev-app-acl.log`.
- [x] 4.3 Implement the Membership Resolver and authenticated Tenant Context dependency: parse
      `X-Tenant-ID`, use user-scoped Membership RLS, verify active membership/role and active Tenant,
      construct server-owned `TenantContext`, and set transaction-local `eaos.tenant_id` only after
      verification. Evidence: `backend/app/services/membership_resolver.py`,
      `backend/app/api/deps.py`, `backend/app/core/tenancy.py`, `backend/tests/test_membership_resolver.py`,
      and `evidence/stage-4/stage4-context-console.log`.
- [x] 4.4 Implement a request-scoped transaction/UoW with parameterized `set_config(..., true)`, shared
      session for auth/membership/tenant/business operations, commit/rollback on all exception paths,
      no tenant switching, and pool-safe GUC cleanup; verify with real `eaos_app` PostgreSQL tests.
      Evidence: `backend/app/core/uow.py`, `scripts/verify-stage4-context.py`,
      `scripts/verify-stage4-context.ps1`, `evidence/stage-4/stage4-context-console.log`, and
      `backend/tests/test_me.py`/`test_membership_resolver.py`.
- [x] 4.5 Implement the centralized RBAC runtime: immutable ten-permission registry, exact
      owner/admin/operator/auditor/viewer matrix, server-only `TenantContext` authorization service,
      reusable `require_permission` FastAPI dependency, default deny for unknown/empty permissions and
      roles, and real PostgreSQL/FastAPI role/isolation tests. Evidence:
      `backend/app/core/rbac.py`, `backend/app/api/deps.py`, `backend/tests/test_rbac.py`,
      `scripts/verify-stage4-context.py`, and `evidence/stage-4/stage4-context-console.log`.
- [x] 4.6 Implement the cross-tenant API security suite: disposable PostgreSQL with actual `eaos_app`,
      production UoW/auth/TenantContext/RBAC dependencies, controlled test tokens, synthetic
      tenant-owned records with test-only RLS, selector/body/path tampering, membership isolation,
      object read/update/delete denial, RBAC+tenant combination, concurrency/pool isolation, and
      information-disclosure checks. Evidence:
      `scripts/verify-stage4-cross-tenant.py`, `scripts/verify-stage4-cross-tenant.ps1`,
      `evidence/stage-4/stage4-cross-tenant-console.log`, and
      `docs/reports/PHASE-1B-STAGE-4-TASK-4.6-CROSS-TENANT-SECURITY-IMPLEMENTATION-REPORT.md`.

## 5. Persistent Agent Registry Backend

- [x] 5.1 Add the `agents` table with UUID ID, tenant ownership, tenant-unique permanent slug, status,
      risk, type, configuration, revision, creator/updater, archive metadata, and timestamps; add the
      append-only `agent_events` table and indexes/constraints; verify migration upgrade/downgrade on
      real PostgreSQL. Evidence: `20261105_0006_agent_registry.py`,
      `backend/app/domain/models.py`, `scripts/verify-stage5-1-schema.ps1`,
      `scripts/verify-stage5-1-schema.py`, `evidence/stage-5/stage5-1-schema-console.log`, and
      `docs/reports/PHASE-1B-STAGE-5-1-IMPLEMENTATION-REPORT.md`.
- [x] 5.2 Add Agents and `agent_events` RLS policies and grants after the tables exist,
      requiring both tenant context and current-user membership; verify policies are enabled/forced,
      app-role grants are least-privilege (no DELETE on agents; append-only events), and `users` remains
      non-exposed by API. Evidence: `20261105_0007_agent_rls_grants.py`,
      `backend/app/core/database_security.py`, `scripts/verify-stage5-2-rls.ps1`,
      `scripts/verify-stage5-2-rls.py`, `evidence/stage-5/stage5-2-rls-console.log`, and
      `docs/reports/PHASE-1B-STAGE-5-2-IMPLEMENTATION-REPORT.md`.
- [x] 5.3 Implement validated Agent schemas/configuration, repository, role/lifecycle policy, archive/
      restore rules, lifecycle journal writes, and services; verify rejection of invalid config, foreign
      tenant/creator fields, illegal transitions, duplicate/reused slugs, missing reasons, and unauthorized
      role operations. Evidence: `backend/app/repositories/agent_repository.py`,
      `backend/app/repositories/agent_event_repository.py`, `backend/app/services/agent_service.py`,
      `backend/app/domain/agent_config.py`, `backend/app/domain/agent_lifecycle.py`,
      `backend/app/domain/exceptions.py`, `backend/tests/test_agent_*.py`,
      `scripts/verify-stage5-3.ps1`, `scripts/verify-stage5-3.py`,
      `evidence/stage-5/stage5-3-service-console.log`, and
      `docs/reports/PHASE-1B-STAGE-5-3-IMPLEMENTATION-REPORT.md`.
      RBAC prerequisite completed separately: `agent:activate` is Owner/Admin-only.
- [x] 5.4 Add Agent list/create/detail/update/lifecycle/event-history API routes with verified
      TenantContext, RBAC, Request UoW, bounded keyset pagination, strong ETag/If-Match, standard
      envelopes, and the persisted registry replacing the static seed API; verify no physical purge
      route exists, archive/restore require reasons, handlers contain no business SQL, and error status
      mappings are correct. Evidence: `backend/app/api/routes/agents.py`,
      `backend/app/schemas/agents.py`, `backend/app/api/etag.py`, `backend/app/api/pagination.py`,
      `scripts/verify-stage5-4-api.ps1`, `scripts/verify-stage5-4-api.py`,
      `evidence/stage-5/stage5-4-api-console.log`, and
      `docs/reports/PHASE-1B-STAGE-5-4-IMPLEMENTATION-REPORT.md`.
- [x] 5.5 Remove `agents.json`, `AgentCatalogService`, seed-only dependencies, seed response fields, and
      seed-only tests; verify no runtime seed path remains and test coverage is replaced by persistent
      registry tests.
      Evidence: completed as part of Stage 5.4; the backend seed files/service/route/dependencies/fields/
      tests are absent, and the persisted Agent API tests replace the seed tests. Verification:
      `scripts/verify-stage5-4-api.ps1`, `scripts/verify-stage5-4-api.py`,
      `evidence/stage-5/stage5-5a-api-closure.log`, and
      `docs/reports/PHASE-1B-STAGE-5-5-CLOSURE-REPORT.md`. This backend task does not include the
      Console seed UI, whose cleanup remains Stage 7.1.
- [x] 5.6 Add real PostgreSQL registry integration tests for CRUD, pagination boundaries, filters,
      tenant-unique permanent slugs, lifecycle transitions, archive/restore reason validation, lifecycle
      journal actor/time/reason/request-ID fields, no physical purge, role matrix, tenant isolation,
      missing/wrong/mismatched GUCs, and unauthenticated access; verify with actual Keycloak tokens and
      app-role connections.
      Evidence: 174/174 real Keycloak-signed API checks passed using real Uvicorn, PostgreSQL 16
      `eaos_app`, two isolated tenants and five local roles; JWKS rotation and expired-token checks are
      included. Harness: `scripts/verify-stage5-6.ps1`, `scripts/verify-stage5-6.py`; log:
      `evidence/stage-5/stage5-6-final2.log`; report:
      `docs/reports/PHASE-1B-STAGE-5-6-IMPLEMENTATION-REPORT.md`. Stage 4 (49/48/17), Stage 5.2 (53),
      Stage 5.3 (97) and Stage 5.4 (141) regressions passed. Browser Authorization Code + PKCE remains
      Stage 6, not part of this backend API verification.
- [x] 5.7 Update the Agent API documentation and `docs/ADR/0009-persistent-agent-registry.md` with final
      routes, fields, role matrix, lifecycle, archive/restore, lifecycle-journal, slug-reservation, and
      deletion rules; verify examples execute against the running API.
      Evidence: Stage 5.7 updated `docs/AGENT-REGISTRY-API.md`, ADR-0009 (including removal of the
      obsolete DELETE-archive claim), ADR-0011 status, `docs/KEYCLOAK-DEVELOPMENT.md`,
      `docs/DEVELOPMENT.md`, and `README.md`; executable examples are
      `scripts/examples/agent-registry-api.ps1`; the disposable real-Keycloak smoke test
      `scripts/verify-stage5-7.ps1` passed 29/29 (including all required 401/403/404/409/412/422/428
      checks). Evidence: `evidence/stage-5/stage5-7-smoke-final.log`; report:
      `docs/reports/PHASE-1B-STAGE-5-7-IMPLEMENTATION-REPORT.md`.

## 6. Console Identity, Protected Routes, and Tenant Context

- [ ] 6.0 Close the two architecture/security gate blockers before Console work: add authenticated,
      self-scoped `GET /api/v1/me/tenants` with active-membership/active-tenant discovery and no tenant
      GUC/header requirement; split API runtime settings from migration-owner settings; verify host and
      container credential isolation; add API/Zod/OpenAPI/tests/docs. Do not start AuthProvider, login,
      or tenant-selector UI.
      H-1 and non-privileged AppSettings/launcher isolation are implemented and tested. API settings
      no longer read root `.env`; host launchers use an explicit allowlist. H-2 remains **BLOCKED**:
      the current Windows session is not elevated, so the dedicated API identity and protected
      migration-file ACL cannot be created or verified. See
      `docs/reports/PHASE-1B-STAGE-6-0-H2-R2A-IMPLEMENTATION-REPORT.md`. Do not check 6.1–6.6.
      Python 3.13 project compatibility migration is tracked separately in
      `docs/reports/PHASE-1B-STAGE-6-0-H2-R2B-2B-6C-PY313-PROJECT-MIGRATION.md`; the 3.13.17 runtime is
      not installed and the H-2 runtime gate remains open.
      F1 PostgreSQL test harness implementation is tracked in
      `docs/reports/PHASE-1B-STAGE-6-0-H2-R3-F1-POSTGRES-HARNESS-IMPLEMENTATION.md`; it does not run
      PostgreSQL or prove RLS/migration feasibility.
- [ ] 6.1 Use the already locked OIDC frontend dependencies and environment configuration; implement a
      real Authorization Code + PKCE auth provider with memory-held access tokens and no localStorage/
      Zustand token persistence; verify callback, refresh, and logout behavior in unit/integration tests.
- [ ] 6.2 Add `/login`, `/auth/callback`, `/auth/signed-out`, protected route guards, safe return paths,
      and authenticated no-tenant/no-permission states; verify unauthenticated access never renders
      protected Agent data.
- [ ] 6.3 Extend the shared API client with bearer/tenant headers, POST/PATCH/DELETE, new Zod schemas,
      and centralized `401`/`403` handling; verify request tests and unauthorized cache clearing.
- [ ] 6.4 Replace the static “No auth” badge with a real user menu, logout, tenant selector, and verified
      `/me` + `/me/tenants` data; verify no fake user/tenant/count and no email, OIDC subject, or raw
      claim is rendered.
- [ ] 6.5 Scope query keys and caches by user/tenant and clear tenant data on switch/logout/session expiry;
      verify with Vitest and a real browser that tenant A data never appears in tenant B views.
- [ ] 6.6 Update Nginx CSP, CORS documentation, and frontend identity/tenant docs; verify a real browser
      can complete Keycloak login and API calls through the configured origins without wildcards.

## 7. Console Agent Registry Management

- [ ] 7.1 Update shared Agent types and Overview/list/detail views for persisted UUID Agents, new status
      values, real summary counts, and removal of seed notices, seed badges, and fake read-only labels;
      verify all UI data originates from authenticated tenant-scoped APIs.
- [ ] 7.2 Add Agent create and edit pages using React Hook Form + Zod, with slug/name/description/type/risk/
      configuration fields and inline validation; verify successful persistence and API error handling.
- [ ] 7.3 Add role-aware lifecycle, archive, and restore actions with confirmation and a required
      reason; verify Operator/Auditor/Viewer cannot mutate lifecycle/archive/restore, Admin/Owner
      behavior, no misleading physical-delete action, and backend denial of unauthorized actions.
- [ ] 7.4 Add browser tests for sign-in, tenant selection, Agent create/edit/status/archive/restore,
      unauthorized UI, and cross-tenant data invisibility; verify Playwright uses real Keycloak and real
      PostgreSQL, and capture actual screenshots.

## 8. Security Integration, CI, and Final Acceptance

- [ ] 8.1 Update Docker Compose/API/Console wiring so the full local stack starts through documented
      PowerShell commands with real Keycloak, both database roles, migrations, and no auto-migration as the
      runtime role; verify from clean volumes and existing volumes.
- [ ] 8.2 Update CI to run Prettier, ESLint, TypeScript, Vitest, build, Ruff, unit pytest, real PostgreSQL
      integration, real Keycloak OIDC integration, and Playwright; verify YAML/schema and do not claim
      remote GitHub success until a real run is observed.
- [ ] 8.3 Execute the full quality and security suite locally, recording raw outputs and exact pass/fail
      counts for token scenarios, RLS cross-tenant scenarios, pool/rollback behavior, role matrix, Agent
      CRUD, and browser flows; fix failures without weakening tests or deleting negative cases.
- [ ] 8.4 Write `docs/PHASE-1B-IMPLEMENTATION-REPORT.md` and
      `docs/PHASE-1B-SECURITY-VERIFICATION.md` with actual commands/results, environment limitations,
      screenshots, migration details, raw evidence index, and explicit unresolved items; verify all claims
      are backed by files or observed output.
- [ ] 8.5 Update README, DEVELOPMENT, ARCHITECTURE, API docs, migration guide, Keycloak setup, Windows
      scripts, security testing documentation, and OpenSpec task evidence; verify documented commands and
      relative links.
- [ ] 8.6 Perform final acceptance review against all 14 acceptance criteria, then stop. Do not start Agent
      Runtime, MCP Gateway, policy center, approvals, traces, audit, telemetry, or Kubernetes work.

## Workflow follow-up

- Archive this OpenSpec change only after implementation, verification, and user review are complete.
- Verify the archived change retains all required task evidence and does not modify frozen Phase 1-A files
  without a separate approved documentation change.
