# Stage 1 Design Reconciliation — Identity, Tenant Isolation, and Agent Registry

- **Change:** `phase-1-b-identity-tenancy-registry`
- **Date:** 2026-11-05
- **Status:** Reconciled; awaiting architecture review before Stage 2
- **Implementation status:** No OIDC, RLS, database-role, Keycloak-realm, migration, or Agent Registry
  behavior was implemented. This report is a design/consistency record, not an implementation claim.

## 1. Inputs Re-read

The reconciliation reviewed the current on-disk artifacts, not prior chat summaries:

- `proposal.md`
- `design.md`
- `tasks.md`
- `specs/identity-authentication/spec.md`
- `specs/tenant-isolation/spec.md`
- `specs/agent-registry/spec.md`
- `docs/ADR/0007-oidc-identity.md`
- `docs/ADR/0008-tenant-isolation-and-rls.md`
- `docs/ADR/0009-persistent-agent-registry.md`
- current phase-1-A database/API/Console baseline and Stage 1 test evidence

The user explicitly authorized Stage 1 on 2026-11-05 and directed the revisions below.

## 2. Design Problems Found and Resolved

### 2.1 `users` boundary was distributed and insufficiently explicit

**Problem:** no-JIT and `(issuer, subject)` mapping existed mainly in ADR-0007, while ADR-0008 treated
`users` only as a grant. The earlier design did not clearly prohibit user-directory endpoints, ad-hoc
user lookup, or email/subject leakage in business responses.

**Revision:**

- ADR-0008 now has an explicit “Global identity directory and Identity Repository boundary”.
- The unique identity key is `(issuer, subject)`; email is never a lookup/linking key.
- Unknown/inactive OIDC subjects fail with 403; no JIT local creation.
- Identity access is behind a dedicated `IdentityRepository` boundary.
- No ordinary business user list/search/arbitrary lookup endpoint exists.
- `/me` is self-scoped and minimal.
- Business responses must not expose email, issuer, subject, or raw token claims; Agent `created_by`
  exposes only minimum local display identity.
- `users` remains a non-tenant global table without RLS; that residual risk is explicit and mitigated
  by least-privilege DB access and API non-exposure.

### 2.2 GUC/RLS trust boundary was understated

**Problem:** the old design said RLS was defense-in-depth but did not clearly state that a compromised
application credential or arbitrary SQL execution capability can change `eaos.user_id`/`eaos.tenant_id`.

**Revision:** ADR-0008 and design now state explicitly that this architecture **cannot resist arbitrary
application-layer compromise**. The application-controlled GUCs are trusted by RLS. The controls that
remain mandatory are secret protection, DB credential scope, network restrictions, application
authorization, and GUC-setting code review.

### 2.3 Agent RLS was tenant-only and would not reject a wrong user/tenant GUC pair

**Problem:** a policy using only `tenant_id = eaos.tenant_id` would allow an application role session
with a valid tenant GUC and a different user GUC to read that tenant. That fails the required
wrong-identity/tenant negative test and is weaker defense-in-depth.

**Revision:**

- `tenant_memberships`: self-read by `eaos.user_id`.
- `tenants`: membership-existence policy based on `eaos.user_id`; no GUC-only tenant access.
- `agents`: requires both the selected tenant GUC and an existing membership of the current user in that
  tenant for `USING` and `WITH CHECK`.
- `agent_lifecycle_events`: same tenant+membership boundary; SELECT/INSERT only through grants.
- Missing user GUC, missing tenant GUC, wrong tenant GUC, and mismatched user/tenant pair all default to
  deny.
- Application-level membership and role authorization remains mandatory; RLS is defense-in-depth.

### 2.4 Agent lifecycle and deletion semantics were unsafe/incomplete

**Problem:** the previous design made `archived` terminal, made hard deletion the default, and left slug
reuse, restore, deletion reasons, and historical references ambiguous.

**Revision — ADR-0009 and `agent-registry` spec:**

- `archived` is retained and restorable by Owner/Admin to `draft` only; restoration is not direct to the
  prior active state.
- Default `DELETE` is **archival**, requires Owner/Admin and a non-empty reason, and returns the archived
  record. It is not a physical delete.
- Archive records `archived_at`, `archived_by`, revision increment, and an append-only lifecycle event
  with actor, time, reason, and request ID.
- Restore requires a reason and appends a `restored` event; prior events remain immutable.
- Slugs are immutable and **permanently reserved within a tenant**, including after archive/restore and
  any future purge.
- Physical purge is **not exposed by any Phase 1-B API**. A future purge must be separately approved,
  Owner-only, archived-only, retention/reference-aware, and must preserve immutable tombstone history
  and slug reservation. It may never cascade away referenced runtime/audit history.
- `agent_lifecycle_events` is an append-only operational journal. It is explicitly **not** a Phase 1-C
  tamper-evident audit evidence chain.
- `agent_versions` remains deferred; no version table is introduced in Phase 1-B.

This resolves the requirement to record actor/time/reason/associated correlation without pretending to
implement the later audit-evidence system.

### 2.5 Direct Access Grant boundaries were not explicit enough

**Revision:** ADR-0007, design, identity spec, and tasks now state:

- Direct Access Grant is permitted only in the dedicated `enterprise-agent-os-test` realm and dedicated
  test-only client.
- The development realm/public SPA client and production clients must not enable it.
- Browser sign-in is Authorization Code + PKCE only.
- Test credentials come only from ignored environment values or CI secret storage; no test password is
  committed.
- Test identities/tenants/data are isolated from development/production.
- Test tokens are real Keycloak tokens and must pass the same validation as browser tokens.
- Test realm import is restricted to the test/CI profile.

### 2.6 Dependency versions were not locked

**Problem:** the earlier design listed candidate versions but had no lockfile evidence.

**Revision:** Stage 1 added and frozen-locked:

- backend: `pyjwt[crypto]==2.15.1`, `cryptography==50.0.2`
- frontend: `oidc-client-ts==3.5.0`, `react-oidc-context==3.3.1`
- Keycloak `26.8.1` image digest verified:
  `sha256:3f3c5f8e03c614774b4bd9173b88391fefa4153bfc010d8012d59ad825377332`

No OIDC behavior was added; the libraries are unused until implementation.

### 2.7 Task ordering violated table/RLS dependencies

**Problem:** the earlier task list required Agents and lifecycle-event RLS before the corresponding tables
existed.

**Revision:** the task order is now:

1. membership/tenant base RLS;
2. create Agent and lifecycle tables;
3. apply Agents/lifecycle RLS and grants;
4. implement schemas/services/routes;
5. run real PostgreSQL and Keycloak integration tests.

Feature tasks still remain unchecked; only Stage 1 authorization, dependency-lock, and reconciliation
tasks are checked with evidence.

### 2.8 Minor consistency corrections

- Corrected the `isssuer` typo in the JWT test task.
- Replaced the proposal’s “non-bypassable” phrasing with the precise `NOBYPASSRLS` role requirement.
- Added archived lifecycle/response fields and restore endpoints consistently across ADR, design, spec,
  and tasks.
- Updated console task wording from physical deletion to archive/restore with reasons.
- Updated tenant/RLS test steps to include concurrent A/B pool isolation and mismatched GUCs.

## 3. Revised Artifacts

| Artifact                                     | Revision summary                                                                                                     |
| -------------------------------------------- | -------------------------------------------------------------------------------------------------------------------- |
| `docs/ADR/0007-oidc-identity.md`             | Direct Access isolation; Identity Repository/privacy; locked dependency status                                       |
| `docs/ADR/0008-tenant-isolation-and-rls.md`  | Global user directory boundary; GUC trust boundary; membership-bound RLS; expanded negative tests                    |
| `docs/ADR/0009-persistent-agent-registry.md` | Archive-first lifecycle; restore; append-only event journal; permanent slug; deferred physical purge; archive fields |
| `proposal.md`                                | Identity privacy, archive/restore/journal, Direct Access isolation, dependency baseline, Stage 2 gate                |
| `design.md`                                  | Matching identity/RLS/lifecycle/API/UI/testing decisions; task ordering and Stage 2 entry gate                       |
| `specs/identity-authentication/spec.md`      | User-directory/minimisation and test-client isolation requirements                                                   |
| `specs/tenant-isolation/spec.md`             | Missing/wrong GUC, mismatched pair, pool/rollback isolation requirements                                             |
| `specs/agent-registry/spec.md`               | Permanent slug, archive/restore, lifecycle journal, no ordinary physical delete                                      |
| `tasks.md`                                   | New security work and dependency order; Stage 1 evidence for checked tasks                                           |

## 4. Security Requirement Traceability

| Security requirement                                            | ADR / design                                          | Capability spec         | Implementation task     | Required real test                                |
| --------------------------------------------------------------- | ----------------------------------------------------- | ----------------------- | ----------------------- | ------------------------------------------------- |
| JWT signature/issuer/audience/time/JWKS                         | ADR-0007 §Token validation; design §2                 | identity-authentication | 3.1, 3.2, 3.6, 3.7      | Real Keycloak token matrix                        |
| Identity mapping only `(issuer, subject)`; no JIT/email linking | ADR-0007 §Local principal; ADR-0008 §Global directory | identity-authentication | 3.3                     | Real Keycloak unknown/inactive user; no local row |
| No user directory/response leakage                              | ADR-0008 §Global directory; design §3                 | identity-authentication | 3.3, 3.5, 4.4           | API/user-response assertions                      |
| Tenant selector never authorization                             | ADR-0008 §Tenant context; design §4                   | tenant-isolation        | 4.3, 4.4                | Real app-role + API tests                         |
| App role least privilege                                        | ADR-0008 §Database roles; design §5                   | tenant-isolation        | 2.2, 2.3, 4.2, 4.4      | `pg_roles`, ownership, DDL denial                 |
| Transaction-local user+tenant context                           | ADR-0008 §Tenant context; design §5                   | tenant-isolation        | 4.3, 4.5                | pool/rollback/concurrency tests                   |
| Membership-bound RLS for Agents/events                          | ADR-0008 §RLS; design §5                              | tenant-isolation        | 5.2, 5.6                | wrong/missing/mismatched GUC tests                |
| Direct Access Grant isolation                                   | ADR-0007 §Direct Access; design §1/§10                | identity-authentication | 2.5, 2.6, 3.6           | test-realm client config and real token tests     |
| Archive/restore reasons and lifecycle history                   | ADR-0009 §Archive; design §7                          | agent-registry          | 5.1, 5.3, 5.6, 7.3, 7.4 | real DB + Playwright tests                        |
| Permanent slug, no physical purge API                           | ADR-0009 §Lifecycle; design §7/§8                     | agent-registry          | 5.1, 5.3, 5.6           | slug reuse conflict; 404/405 purge absence        |
| No email/issuer/subject in business responses                   | ADR-0008 §Global directory                            | identity-authentication | 3.5, 4.4, 5.6           | serialized response tests                         |
| GUC compromise boundary                                         | ADR-0008 §GUC/RLS                                     | tenant-isolation        | 4.6                     | documented boundary + spoof-pair test             |

## 5. OpenSpec Consistency Check

Current results:

- `openspec status --change "phase-1-b-identity-tenancy-registry" --json`: all four planning artifacts
  `done`; change root resolved to
  `openspec/changes/phase-1-b-identity-tenancy-registry`.
- `openspec validate "phase-1-b-identity-tenancy-registry" --strict`: **valid**.
- Task counts at report time: **3 checked** (Stage 1 approval, dependency lock, design/baseline
  completion) and **45 unchecked** implementation/preflight tasks.
- No unchecked OIDC/RLS/registry/deployment task is represented as implemented.
- All checked tasks cite Stage 1 reports or evidence files.
- No existing Phase 1-A capability spec was modified; the three Phase 1-B capability deltas remain
  additive.
- No frozen Phase 1-A source or spec was edited.

Final raw check: [consistency-check.txt](evidence/stage-1/consistency-check.txt).

## 6. Decisions Still Requiring Architecture Review

1. Accept the strengthened Agent RLS policy requiring membership in addition to tenant context.
2. Accept the global `users` directory without RLS, given the no-API/no-leakage controls and explicit
   residual risk.
3. Accept archive-first deletion, Owner/Admin restore-to-draft, permanent slug reservation, and no
   physical purge API in Phase 1-B.
4. Accept the append-only `agent_lifecycle_events` table as an operational journal, not Phase 1-C audit
   evidence.
5. Confirm the Keycloak test realm/client split and Direct Access isolation.
6. Resolve the 8080 port collision (stunnel) and provide the approved local Keycloak port.
7. Accept dependency pins and the fact that installed OIDC libraries are currently unused.
8. Approve Stage 2 to create database roles, Keycloak infrastructure, and migrations.

## 7. Explicit Non-Implementation Statement

Stage 1 did **not**:

- create an `eaos_app` role or change database ownership/RLS;
- create a Keycloak realm/client or start Keycloak;
- change Docker Compose, `.env`, or application startup;
- add an OIDC route, auth dependency, token validator, login UI, or protected router;
- add Agent tables, migrations, CRUD, archive/restore, or lifecycle journal;
- alter existing users/tenants or write test data into the live database;
- create a Git commit.

The only implementation-side changes are dependency declarations and their lockfiles, authorized by the
Stage 1 dependency-lock scope.
