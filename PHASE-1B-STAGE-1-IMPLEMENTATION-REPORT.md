# Phase 1-B Stage 1 — Implementation Report

- **Project:** Enterprise Agent OS (`E:\openSpec\enterprise-agent-os`)
- **Stage:** 1 — Design Reconciliation, Baseline & Dependency Lock
- **Date:** 2026-11-05
- **Status:** **COMPLETE FOR STAGE 1 — STOPPED FOR ARCHITECTURE REVIEW**
- **Change:** `phase-1-b-identity-tenancy-registry`
- **Baseline commit:** `060755cb8a46eef74f54ca3a494acf915a7d0254` (`master`)
- **Commits created by this stage:** None

This report distinguishes completed work, verified results, intentionally incomplete work, pending
decisions, and residual risks. It does not claim that any OIDC, RLS, Keycloak, database-role, or Agent
Registry feature is implemented.

## 1. Completed

### 1.1 Repository and baseline inspection

- Verified branch `master`, HEAD `060755c`, 210 tracked files, and a **clean worktree before Stage 1**.
- Confirmed the HEAD commit was created by the project owner at 2026-11-05 18:50 +0800; Stage 1 did not
  create or amend a commit.
- Inventoried Phase 1-A backend, Console, packages, infrastructure, tests, migrations, dependency
  manifests, and lockfiles.
- Recorded current containers, images, ports, `.env` key names, and normalized tool versions.
- Started only the existing PostgreSQL/Redis/OPA services for migration/health/E2E checks, then stopped
  them. No service or schema was changed.

### 1.2 Design reconciliation

- Revised **ADR-0007** with explicit Direct Access Grant isolation and Identity Repository/privacy
  boundaries.
- Revised **ADR-0008** with:
  - the global `users` directory and no-JIT/no-email-linking/no-user-directory rules;
  - Identity Repository isolation and response minimisation;
  - the explicit application-controlled GUC trust boundary;
  - membership-bound RLS policies for tenants, Agents, and lifecycle events;
  - negative tests for wrong/missing/mismatched GUCs and pool/rollback isolation.
- Revised **ADR-0009** with archive-first deletion, Owner/Admin restore-to-draft, permanent slug
  reservation, an append-only lifecycle journal, and deferred physical purge rules.
- Synchronized `proposal.md`, `design.md`, all three capability specs, and `tasks.md`.
- Fixed task dependency ordering: Agent/event RLS now follows table creation.
- Added the test-realm/Direct-Access isolation boundary and no-secret-in-repository rule.

### 1.3 Dependency lock

- Added and locked `pyjwt[crypto]==2.15.1` and `cryptography==50.0.2` on the backend.
- Added and locked `oidc-client-ts==3.5.0` and `react-oidc-context==3.3.1` on the Console.
- Verified frozen installs and actual imported versions.
- Recorded the Keycloak 26.8.1 multi-architecture digest.
- No existing Phase 1-A dependency was upgraded.
- No application source imports or uses the new packages.

### 1.4 Stage 1 reports

- [STAGE-1-BASELINE-REPORT.md](openspec/changes/phase-1-b-identity-tenancy-registry/STAGE-1-BASELINE-REPORT.md)
- [STAGE-1-DESIGN-RECONCILIATION.md](openspec/changes/phase-1-b-identity-tenancy-registry/STAGE-1-DESIGN-RECONCILIATION.md)
- [STAGE-1-DEPENDENCY-BASELINE.md](openspec/changes/phase-1-b-identity-tenancy-registry/STAGE-1-DEPENDENCY-BASELINE.md)
- Raw evidence:
  `openspec/changes/phase-1-b-identity-tenancy-registry/evidence/stage-1/`

## 2. Verified

| Verification                  | Actual result                                                                     |
| ----------------------------- | --------------------------------------------------------------------------------- |
| Branch/HEAD/worktree          | `master`, `060755c`, clean before Stage 1                                         |
| Alembic current               | `0001_initial_tenancy (head)`                                                     |
| Current DB role               | `eaos`, superuser, `BYPASSRLS`, table/database owner                              |
| `eaos_app`                    | Absent                                                                            |
| Current RLS                   | Only `tenant_memberships`; `tenants`/`users` unprotected; `eaos` bypasses         |
| users/tenants/memberships     | 0 / 0 / 0 rows                                                                    |
| Compose config                | PASS                                                                              |
| Backend before lock           | Ruff pass, format pass, **22 pytest passed**                                      |
| Frontend before lock          | Prettier/ESLint/TypeScript pass, **16 Vitest passed**, build pass                 |
| Playwright before lock        | **5/5 passed** (`e2e/console.spec.ts`, system Chrome)                             |
| Frozen frontend install       | PASS                                                                              |
| Frozen backend install        | PASS                                                                              |
| Installed versions            | PyJWT 2.15.1, cryptography 50.0.2, oidc-client-ts 3.5.0, react-oidc-context 3.3.1 |
| Backend after lock            | Ruff/format pass, **22 pytest passed**                                            |
| Frontend after lock           | ESLint/TypeScript pass, **16 Vitest passed**, build pass                          |
| Playwright after lock         | **5/5 passed**                                                                    |
| OpenSpec strict validation    | **Valid**                                                                         |
| OpenSpec planning artifacts   | 4/4 `done`                                                                        |
| Stage 1 task progress         | 3 checked (Stage 1 only), 45 implementation/preflight tasks unchecked             |
| Existing containers           | Stopped at handoff; no Keycloak/Keycloak DB started                               |
| No application source changes | Verified by Git status/diff                                                       |

**Playwright limitation:** `e2e/screenshots.spec.ts` was not run because it rewrites tracked
`docs/screenshots` files. The five behavior tests were run. No screenshot claim is made.

## 3. Not Completed by Design

The following are deliberately **not implemented** in Stage 1:

- `eaos_app` creation, role/password provisioning, and grants;
- PostgreSQL migrations, agent/lifecycle tables, RLS changes, and DB data changes;
- Keycloak service/DB/realm/client/test-user setup;
- OIDC login, JWT/JWKS validation, `/me`, protected router, or auth middleware;
- Keycloak/PostgreSQL integration tests for OIDC/RLS;
- Agent CRUD, archive/restore, lifecycle journal implementation, and UI;
- `.env`/Keycloak secret changes;
- Docker Compose/Nginx changes;
- Agent Runtime, MCP Gateway, Policy Center, approvals, runs/traces, audit evidence, telemetry, or
  Kubernetes;
- final Phase 1-B acceptance reports and screenshots.

No business task is marked complete. The only checked tasks are Stage 1 approval, dependency lock, and
design/baseline reconciliation, each with evidence.

## 4. Pending Decisions

Architecture review must decide:

1. Accept the membership-bound Agent RLS policy and documented GUC compromise boundary.
2. Accept the global `users` directory without RLS, with no user-directory API, response minimisation,
   and least-privilege DB access.
3. Accept archive-first deletion, Owner/Admin restore-to-draft, permanent slug reservation, and no
   physical purge API in Phase 1-B.
4. Accept the append-only `agent_lifecycle_events` table as an operational journal, not a tamper-evident
   Phase 1-C audit chain.
5. Confirm Keycloak 26.8.1/digest and the dedicated test realm/client with Direct Access Grant isolated
   from the development/public SPA client.
6. Choose an approved Keycloak host port or resolve the `stunnel.exe` conflict on 8080.
7. Accept the OIDC dependency pins, noting they are installed but unused.
8. Authorize Stage 2: backup, DB roles, Keycloak infrastructure, and migrations.

## 5. Risks

| Risk                                   | Stage 1 status / control                                                                |
| -------------------------------------- | --------------------------------------------------------------------------------------- |
| Current `eaos` is superuser/BYPASSRLS  | Baseline confirmed; not changed until Stage 2                                           |
| GUC spoofing by compromised app/SQL    | Explicitly documented; RLS is defense-in-depth, not absolute                            |
| Global `users` has no RLS              | No user API, response minimisation, restricted DB grant; accepted-risk decision pending |
| Host port 8080 occupied by stunnel.exe | Recorded; Stage 2 requires a port decision                                              |
| No database backup yet                 | Task 1.2 remains pending before destructive Stage 2 work                                |
| Keycloak/Direct Grant not tested       | Only image manifest/dependency availability verified                                    |
| Dependencies unused                    | No OIDC behavior or security acceptance can be inferred from installation               |
| Playwright screenshot utility not run  | Existing tracked screenshots preserved; behavior tests passed                           |
| No remote CI run                       | Local evidence only; no remote success claim                                            |
| Python 3.14 is machine default         | Backend constraints require 3.12; all backend runs used uv/Python 3.12                  |
| No vulnerability/SBOM audit            | Not performed; package-manager policy is not a CVE audit                                |

## 6. Acceptance Checklist

- [x] Repository state confirmed: branch/HEAD/clean pre-Stage worktree recorded.
- [x] No user modifications overwritten: clean baseline, no reset/clean, only authorized files changed.
- [x] ADR-0008 explicitly defines the `users` access boundary.
- [x] ADR-0008 explicitly defines the GUC/RLS trust boundary.
- [x] Negative test design includes wrong tenant GUC, missing user/tenant GUC, mismatched user/tenant,
      rollback, and pool crosstalk.
- [x] ADR-0009 defines archive-first deletion, restore, permanent slug, lifecycle recording, and physical
      purge restrictions.
- [x] Direct Access Grant test isolation is explicit.
- [x] Proposal/design/tasks/specs/ADRs are synchronized; OpenSpec strict validation passes.
- [x] Dependency and environment baseline is recorded.
- [x] Real test execution is evidenced by raw logs, not just static inspection.
- [x] Three Stage 1 reports are delivered.

## 7. Git Scope at Handoff

Stage 1 intentionally leaves the following uncommitted changes:

- three ADR revisions;
- the Phase 1-B proposal/design/tasks and three capability specs;
- four dependency declarations and two lockfiles;
- three Stage 1 reports, this final report, and the Stage 1 evidence directory.

No commit was created. The worktree is intentionally not automatically committed; architecture review
and commit decisions belong to the project owner.

## 8. Stage 2 Gate

**Do not proceed to Stage 2 from this report alone.** The user requested architecture review after
Stage 1. Once approved, Stage 2 may begin with database backup, `eaos_app` role provisioning, Keycloak
database/service, secret bootstrap, and migration planning. Stage 2 must not retroactively claim Stage 1
tests for OIDC/RLS that did not exist.
