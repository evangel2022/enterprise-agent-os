# Tasks — Phase 1-B Identity, Tenant Isolation & Persistent Agent Registry

> Planning only. Do not start any checkbox below until the user explicitly approves the proposal,
> design, ADRs, and the confirmation gates. Every task must be verified by the command or observable
> behavior stated in the task.

## 1. Approval, Baseline, and Dependency Lock

- [ ] 1.1 Obtain explicit user approval for the architecture, role matrix, Keycloak topology, Agent
      contract, no-JIT identity policy, and test strategy; record the approval date in the change; verify
      no implementation files were modified before approval.
- [ ] 1.2 Back up the current local PostgreSQL volume and record pre-upgrade evidence (Alembic head,
      role attributes, table owners, RLS flags, row counts); verify a restore path exists before any
      destructive operation.
- [ ] 1.3 Verify and lock new dependencies: Keycloak 26.8.1 image digest, `pyjwt[crypto]` 2.15.1,
      `cryptography` 50.0.2, `oidc-client-ts` 3.5.0, `react-oidc-context` 3.3.1; run frozen installs and
      record actual resolved versions.

## 2. Database Roles, Secrets, and Keycloak Infrastructure

- [ ] 2.1 Extend `.env.example` and additive bootstrap secret generation for app DB credentials,
      Keycloak admin, Keycloak DB, and dev/test users; verify an existing `.env` is preserved, new values
      are added only when absent, and no secret is tracked by Git.
- [ ] 2.2 Add idempotent PostgreSQL role provisioning for fresh and existing volumes: create `eaos_app`
      as login/non-superuser/no-BYPASSRLS, not a table/database owner, and not a member of the bootstrap
      role; verify live `pg_roles`, ownership, and `SET ROLE` attempts with actual SQL.
- [ ] 2.3 Split migration execution from the API runtime: remove Alembic from the API entrypoint and add
      a migration service/script using bootstrap credentials; verify the API container receives only
      `eaos_app` credentials and startup waits for successful migration.
- [ ] 2.4 Add dedicated `keycloak-db` and pinned Keycloak services with volumes, health checks, realm
      import mount, bounded resource settings, and startup dependencies; verify both services become
      healthy and the discovery endpoint reports the configured issuer.
- [ ] 2.5 Add secret-free dev/test realm configuration with public SPA client, API audience mapper, PKCE
      settings, redirect/web origins, test-only automation client/realm, and no production credentials;
      verify a clean Keycloak startup imports the realm without secret literals in tracked files.
- [ ] 2.6 Add a gated dev/test identity provisioning script that uses the real Keycloak Admin API to
      create/obtain users, then provisions matching local users/memberships through bootstrap DB
      credentials; verify credentials and subject IDs are generated/fetched, not hardcoded.
- [ ] 2.7 Update Windows bootstrap/dev scripts and Keycloak/role documentation; verify documented commands
      from a clean volume and from the existing Phase 1-A volume.

## 3. Backend OIDC Authentication

- [ ] 3.1 Add OIDC settings for issuer, audience, JWKS URI, allowed algorithms, clock skew, cache TTL,
      refresh cooldown, and HTTP timeouts, with production-safe validation; verify missing/insecure
      required configuration fails closed in tests.
- [ ] 3.2 Implement a strict JWT validator with signature/algorithm/isssuer/audience/time/JWKS behavior;
      verify tests cover valid, invalid signature, expired, wrong issuer, wrong audience, future `nbf`,
      unavailable JWKS, and decode-only rejection.
- [ ] 3.3 Add OIDC identity fields and constraints to users plus repository lookup by
      `(issuer, subject)`; verify no JIT user creation, no email-based linking, unknown/inactive users are
      denied, and existing non-OIDC users are not silently linked.
- [ ] 3.4 Move business routes behind a default-protected API router; add bearer extraction, local
      principal resolution, `401` challenge headers, safe auth error mapping, and CORS `Authorization`
      support; verify health stays public and all other routes reject anonymous access.
- [ ] 3.5 Add `GET /api/v1/me` returning the verified local principal and only its active memberships;
      verify with real tokens and a tenant-less request, and document its contract.
- [ ] 3.6 Build a real Keycloak integration suite for token validation and unknown-user behavior; verify
      tokens are obtained from the real test realm, never locally mocked, and all listed OIDC scenarios
      execute.
- [ ] 3.7 Implement JWKS rotation/cache-refresh behavior and a real Keycloak key-rotation test using the
      Admin API; verify new keys are accepted without restart and stale/unknown keys fail safely.
- [ ] 3.8 Update API auth documentation and `docs/ADR/0007-oidc-identity.md` with implementation facts;
      verify the documented issuer/audience/redirect settings match the checked-in realm and `.env.example`.

## 4. Tenant Isolation and RLS

- [ ] 4.1 Migrate membership roles from `member` to `developer`, update constraints/models/tests, and
      grant no implicit privileges; verify existing `member` rows (if any) are converted exactly once and
      Owner/Admin/Developer/Viewer behavior matches the approved matrix.
- [ ] 4.2 Add/replace RLS and grants for `tenant_memberships`, `tenants`, and `agents` using the proposed
      non-recursive policies; verify policies are enabled/forced, app role grants are least-privilege, and
      `users` remains non-exposed by API.
- [ ] 4.3 Implement the authenticated tenant dependency/unit of work with `set_config(..., true)`,
      membership verification before tenant context, and transaction rollback/commit cleanup; verify
      session-level `SET` is absent from the protected path.
- [ ] 4.4 Add real PostgreSQL integration tests using the actual `eaos_app` role for tenant-local reads and
      writes, cross-tenant read/update/delete rejection, missing context default deny, `/me` isolation,
      role permission denial, and tenant suspension behavior.
- [ ] 4.5 Add real PostgreSQL connection-pool/transaction tests: pool size 1 across A → none → B, exception
      rollback followed by a B query, and no residual GUC after request completion; verify evidence is
      retained.
- [ ] 4.6 Update the tenant/RLS migration documentation and security runbook; verify README/DEVELOPMENT
      distinguish bootstrap and app credentials and no longer claim RLS is merely reserved.

## 5. Persistent Agent Registry Backend

- [ ] 5.1 Add the `agents` table and indexes/constraints for UUID ID, tenant ownership, tenant-unique
      immutable slug, status, risk, type, configuration, revision, creator/updater, and timestamps;
      verify migration upgrade/downgrade on real PostgreSQL.
- [ ] 5.2 Implement validated Agent schemas/configuration, repository, role/lifecycle policy, and services;
      verify rejection of invalid config, foreign tenant/creator fields, illegal transitions, duplicate
      slugs, and unauthorized role operations.
- [ ] 5.3 Add Agent list/create/detail/update/status/delete/summary API routes with server-side pagination,
      bounded filters/search, sort allowlists, and standard envelopes; verify handlers contain no data
      access logic and all error status mappings.
- [ ] 5.4 Remove `agents.json`, `AgentCatalogService`, seed-only dependencies, seed response fields, and
      seed-only tests; verify no runtime seed path remains and test coverage is replaced by persistent
      registry tests.
- [ ] 5.5 Add real PostgreSQL registry integration tests for CRUD, pagination boundaries, filters,
      tenant-unique slugs, lifecycle transitions, deletion rules, role matrix, tenant isolation, and
      unauthenticated access; verify with actual Keycloak tokens and app-role connections.
- [ ] 5.6 Update the Agent API documentation and `docs/ADR/0009-persistent-agent-registry.md` with final
      routes, fields, role matrix, lifecycle, and deletion rules; verify examples execute against the
      running API.

## 6. Console Identity, Protected Routes, and Tenant Context

- [ ] 6.1 Add and lock the OIDC frontend dependencies and environment configuration; implement a real
      Authorization Code + PKCE auth provider with memory-held access tokens and no localStorage/Zustand
      token persistence; verify callback, refresh, and logout behavior in unit/integration tests.
- [ ] 6.2 Add `/login`, `/auth/callback`, `/auth/signed-out`, protected route guards, safe return paths,
      and authenticated no-tenant/no-permission states; verify unauthenticated access never renders
      protected Agent data.
- [ ] 6.3 Extend the shared API client with bearer/tenant headers, POST/PATCH/DELETE, new Zod schemas,
      and centralized `401`/`403` handling; verify request tests and unauthorized cache clearing.
- [ ] 6.4 Replace the static “No auth” badge with a real user menu, logout, tenant selector, and
      verified `/me` data; verify no fake user, tenant, or count is rendered.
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
- [ ] 7.3 Add role-aware lifecycle actions and deletion confirmation using the approved transition and
      deletion rules; verify Viewer/Developer/Admin/Owner UI behavior and backend denial of unauthorized
      actions.
- [ ] 7.4 Add browser tests for sign-in, tenant selection, Agent create/edit/status/delete, unauthorized
      UI, and cross-tenant data invisibility; verify Playwright uses real Keycloak and real PostgreSQL, and
      capture actual screenshots.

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
