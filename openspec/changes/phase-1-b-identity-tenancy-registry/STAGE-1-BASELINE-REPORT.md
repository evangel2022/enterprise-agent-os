# Stage 1 Baseline Report — Repository, Environment, Database, and Tests

- **Change:** `phase-1-b-identity-tenancy-registry`
- **Stage:** 1 — Design Reconciliation, Baseline & Dependency Lock
- **Date:** 2026-11-05
- **Status:** Complete for Stage 1; architecture review still required before Stage 2
- **Scope:** read-only baseline verification plus authorized design/dependency updates. No OIDC, RLS,
  tenant role, Keycloak realm, database schema, or Agent Registry behavior was implemented.

## 1. Git and Worktree Baseline

The baseline was captured before Stage 1 made any edits.

| Item                               | Actual value                                                   |
| ---------------------------------- | -------------------------------------------------------------- |
| Branch                             | `master`                                                       |
| HEAD                               | `060755cb8a46eef74f54ca3a494acf915a7d0254` (`060755c`)         |
| HEAD subject                       | `Enterprise Agent OS — Phase 1-B 实施任务`                     |
| HEAD author/date                   | `evangel2022 <evangel2022@163.com>`, 2026-11-05 18:50:00 +0800 |
| Tracked files                      | 210                                                            |
| Worktree before Stage 1            | Clean; `git status --porcelain` returned no entries            |
| Uncommitted changes before Stage 1 | None                                                           |
| Commit created by Stage 1          | None                                                           |

The HEAD commit was created by the project owner after the preceding planning turn. Stage 1 did not
invent, amend, reset, or clean any commit. The absence of a commit in the previous turn is no longer the
current state.

Raw record: [git-baseline.txt](evidence/stage-1/git-baseline.txt).

At the Stage 1 handoff the worktree intentionally contains only the authorized design revisions,
dependency-lock changes, Stage 1 reports, and evidence files. No application business source, migration,
Compose service, database schema, Keycloak realm, or user data was changed.

## 2. Repository Inventory Actually Checked

### Phase 1-A implementation and operating files

| Area                   | Checked paths                                                                                                                                                                            |
| ---------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| FastAPI application    | `backend/app/main.py`, `backend/app/core/`, `backend/app/api/`, `backend/app/services/`, `backend/app/repositories/`, `backend/app/domain/`, `backend/app/schemas/`, `backend/app/data/` |
| Backend tests          | `backend/tests/`                                                                                                                                                                         |
| Migrations             | `backend/migrations/`, `backend/migrations/versions/20261105_0001_initial_tenancy.py`                                                                                                    |
| Console                | `apps/console/src/App.tsx`, `apps/console/src/pages/`, `apps/console/src/components/`, `apps/console/src/lib/`, `apps/console/src/stores/`, `apps/console/e2e/`                          |
| Shared packages        | `packages/api-client/`, `packages/ui/`                                                                                                                                                   |
| Runtime/infrastructure | `docker-compose.yml`, `apps/api/Dockerfile`, `apps/console/Dockerfile`, `nginx.conf`, `.env.example`, `.env` key names only                                                              |
| CI and validation      | `.github/workflows/ci.yml`, `scripts/`, `eslint.config.js`, `tsconfig*.json`, `.prettierrc.json`, `pyproject.toml`, `package.json`                                                       |
| Dependency locks       | `pnpm-lock.yaml`, `backend/uv.lock`                                                                                                                                                      |
| Phase 1-A evidence     | `docs/`, existing screenshots, audit/ADR/OpenSpec records                                                                                                                                |

The phase baseline tests below were executed against the actual checked-out implementation; no historical
test counts were reused as current evidence.

### Phase 1-B planning artifacts

| Artifact           | Path                                                                                                      |
| ------------------ | --------------------------------------------------------------------------------------------------------- |
| Audit              | `docs/PHASE-1B-AUDIT.md`                                                                                  |
| Identity ADR       | `docs/ADR/0007-oidc-identity.md`                                                                          |
| Tenant/RLS ADR     | `docs/ADR/0008-tenant-isolation-and-rls.md`                                                               |
| Agent Registry ADR | `docs/ADR/0009-persistent-agent-registry.md`                                                              |
| Proposal           | `openspec/changes/phase-1-b-identity-tenancy-registry/proposal.md`                                        |
| Design             | `openspec/changes/phase-1-b-identity-tenancy-registry/design.md`                                          |
| Tasks              | `openspec/changes/phase-1-b-identity-tenancy-registry/tasks.md`                                           |
| Capability specs   | `specs/identity-authentication/spec.md`, `specs/tenant-isolation/spec.md`, `specs/agent-registry/spec.md` |

## 3. Environment and Toolchain

| Tool                      | Actual version                                                       |
| ------------------------- | -------------------------------------------------------------------- |
| Node.js                   | v26.13.0                                                             |
| pnpm                      | 12.9.1                                                               |
| Python (default `python`) | 3.14.4                                                               |
| Python 3.12 launcher      | 3.12.10                                                              |
| uv                        | 0.12.3                                                               |
| Docker Engine             | 29.9.2                                                               |
| Docker Compose            | v5.6.1                                                               |
| Git                       | 2.56.0.windows.3                                                     |
| OpenSpec                  | 1.16.0                                                               |
| Backend Python constraint | `>=3.12,<3.13`; all backend commands ran through uv with Python 3.12 |

The default `python` executable is 3.14.4, outside the backend constraint. Backend commands used
`uv run --directory backend`, which selected a compatible Python 3.12 environment. This is a local
operator risk if someone bypasses uv, not a validated Python 3.14 compatibility claim.

Raw record: [environment-versions.txt](evidence/stage-1/environment-versions.txt).

### Current containers and ports

Before testing, all three existing Phase 1-A dependency containers were stopped:

| Service    | Image                        | Initial state |
| ---------- | ---------------------------- | ------------- |
| `postgres` | `postgres:16-alpine`         | Exited (0)    |
| `redis`    | `redis:7.4-alpine`           | Exited (0)    |
| `opa`      | `openpolicyagent/opa:1.22.0` | Exited (0)    |

They were started only to verify migration status and run the existing Playwright suite, then stopped
again. No new service was added. At Stage 1 handoff all three are stopped.

Host port **8080 is already occupied by `stunnel.exe`** (PID 13180, `E:\Program Files
(x86)\stunnel\bin\stunnel.exe`). This is a confirmed Stage 2 blocker for the proposed Keycloak port; it
was not terminated or reconfigured.

Docker Compose validation passed with `docker compose config --quiet` (exit 0). Raw record:
[compose-config.log](evidence/stage-1/compose-config.log).

The existing `.env` was inspected by key name only; values were not printed or copied into evidence. It
contains application DB/Redis/OPA/CORS settings and **no Keycloak settings yet**. Stage 1 did not modify
it or add secrets.

## 4. Database Baseline

The existing PostgreSQL 16 volume was started read-only for inspection and stopped afterwards. No
migration, DDL, DML, role creation, or data seed was performed.

| Item                                     | Actual observation                                                           |
| ---------------------------------------- | ---------------------------------------------------------------------------- |
| Alembic current                          | `0001_initial_tenancy (head)`                                                |
| Connected role                           | `eaos`                                                                       |
| Database                                 | `enterprise_agent_os`                                                        |
| `eaos` attributes                        | `rolsuper = true`, `rolbypassrls = true`, `rolcanlogin = true`               |
| Application/table owner                  | `eaos` owns `alembic_version`, `tenant_memberships`, `tenants`, `users`      |
| RLS enabled                              | Only `tenant_memberships`; `tenants`, `users`, `alembic_version` not enabled |
| RLS forced                               | Only `tenant_memberships` has `relforcerowsecurity = true`                   |
| Policy                                   | `tenant_memberships_tenant_isolation`, command `ALL`                         |
| `eaos_app`                               | Absent                                                                       |
| Users / tenants / memberships row counts | `0 / 0 / 0`                                                                  |
| `agents` table                           | Absent                                                                       |

This confirms the historical critical finding: the current Phase 1-A RLS is ineffective because the
runtime/administrative role is a superuser with `BYPASSRLS`. It is recorded as the pre-change baseline,
not as the Stage 1 end state.

Raw records:

- [database-baseline.log](evidence/stage-1/database-baseline.log)
- [database-baseline-extra.log](evidence/stage-1/database-baseline-extra.log)
- [alembic-current.log](evidence/stage-1/alembic-current.log)

## 5. Test and Quality-Gate Baseline

### 5.1 Before dependency lock — current committed implementation

| Gate                    | Command                                                                | Actual result                              |
| ----------------------- | ---------------------------------------------------------------------- | ------------------------------------------ |
| Ruff lint               | `uv run --directory backend ruff check .`                              | PASS — all checks passed                   |
| Ruff format             | `uv run --directory backend ruff format --check .`                     | PASS — 38 files already formatted          |
| pytest                  | `uv run --directory backend pytest -q`                                 | **22 passed** in 0.26s                     |
| Prettier                | `pnpm exec prettier --check .`                                         | PASS                                       |
| ESLint                  | `pnpm lint`                                                            | PASS, zero warnings                        |
| TypeScript strict       | `pnpm typecheck`                                                       | PASS for all workspace projects            |
| Vitest                  | `pnpm test`                                                            | **16 passed** across 4 files               |
| Production build        | `pnpm build`                                                           | PASS, Vite 8.0.0                           |
| Playwright behavior E2E | `pnpm --filter @eaos/console exec playwright test e2e/console.spec.ts` | **5 passed** (7.8s), system Chrome channel |
| Compose config          | `docker compose config --quiet`                                        | PASS (exit 0)                              |
| Migration status        | `uv run --directory backend alembic current`                           | PASS — `0001_initial_tenancy (head)`       |

Raw records:

- [backend-baseline.log](evidence/stage-1/backend-baseline.log)
- [frontend-baseline.log](evidence/stage-1/frontend-baseline.log)
- [playwright-baseline.log](evidence/stage-1/playwright-baseline.log)
- [compose-config.log](evidence/stage-1/compose-config.log)

**Playwright scope:** the existing `e2e/console.spec.ts` behavior suite was executed. The separate
`e2e/screenshots.spec.ts` utility was intentionally not executed because it rewrites tracked
`docs/screenshots/*` artifacts; this Stage 1 constraint avoids overwriting existing files. This is a
recorded limitation, not a passing claim for screenshot regeneration.

### 5.2 After dependency lock — compatibility re-run

The only implementation-side changes were four dependency declarations plus the two lockfiles. No
application source was changed.

| Gate                                    | Actual result                                                                               |
| --------------------------------------- | ------------------------------------------------------------------------------------------- |
| `pnpm install --frozen-lockfile`        | PASS — lockfile up to date                                                                  |
| `uv sync --directory backend --frozen`  | PASS                                                                                        |
| Installed frontend locks                | `oidc-client-ts@3.5.0`, `react-oidc-context@3.3.1`                                          |
| Installed backend locks                 | PyJWT 2.15.1, cryptography 50.0.2                                                           |
| Backend Ruff / format / pytest          | PASS; pytest **22 passed** in 0.17s                                                         |
| ESLint / TypeScript / Vitest / build    | PASS; Vitest **16 passed**                                                                  |
| Playwright behavior E2E                 | **5 passed** (6.2s)                                                                         |
| Prettier immediately after design edits | **FAIL** on 3 revised Markdown files; corrected with Prettier, then final full check passed |
| Docker Compose validation               | PASS (exit 0)                                                                               |

The initial Prettier failure was a document-formatting issue, not an application failure; it was not
suppressed. The final formatted state is validated in the final quality-gate log.

Raw records:

- [dependency-add.log](evidence/stage-1/dependency-add.log)
- [dependency-frozen-check.log](evidence/stage-1/dependency-frozen-check.log)
- [backend-post-lock.log](evidence/stage-1/backend-post-lock.log)
- [frontend-post-lock.log](evidence/stage-1/frontend-post-lock.log)
- [playwright-post-lock.log](evidence/stage-1/playwright-post-lock.log)

## 6. Files Changed by Stage 1

At handoff, the intentional working-tree changes are:

| Type                | Files                                                                                                                       |
| ------------------- | --------------------------------------------------------------------------------------------------------------------------- |
| Design/ADR revision | `docs/ADR/0007-oidc-identity.md`, `docs/ADR/0008-tenant-isolation-and-rls.md`, `docs/ADR/0009-persistent-agent-registry.md` |
| OpenSpec revision   | `proposal.md`, `design.md`, `tasks.md`, all three capability specs                                                          |
| Dependency lock     | `apps/console/package.json`, `pnpm-lock.yaml`, `backend/pyproject.toml`, `backend/uv.lock`                                  |
| New Stage 1 records | three Stage 1 reports, root final report, `evidence/stage-1/*`                                                              |

No files under `backend/app/`, `apps/console/src/`, `packages/`, migrations, `docker-compose.yml`, or
Keycloak configuration were changed. This is verified by the final `git status`/diff check recorded in
[working-tree-after-stage.txt](evidence/stage-1/working-tree-after-stage.txt).

## 7. Unresolved Baseline Issues and Limitations

1. `eaos` is still a superuser with `BYPASSRLS`; `eaos_app` does not exist. Stage 1 was forbidden to
   create it.
2. Keycloak is not in Compose and no realm/test client exists. OIDC functionality is therefore
   unverified; only dependencies and image availability were checked.
3. Port 8080 is occupied by `stunnel.exe`; Stage 2 needs an approved port decision.
4. The local database volume has not been backed up yet. Backup is a pending Stage 2 gate.
5. The screenshot-generating Playwright utility was not run; existing screenshots were preserved.
6. No remote CI/GitHub run occurred; only local gates are evidenced.
7. Phase 1-B security tests against the future `eaos_app`, RLS policies, Keycloak test realm, and
   archive/restore journal cannot run until their implementation stages exist.
8. Python 3.14 is the machine default; all backend verification used uv's Python 3.12 environment.

## 8. Evidence Index

All paths below are relative to this report.

| File                                            | Purpose                                                            |
| ----------------------------------------------- | ------------------------------------------------------------------ |
| `evidence/stage-1/git-baseline.txt`             | Branch, HEAD, clean pre-Stage worktree                             |
| `evidence/stage-1/environment-versions.txt`     | Tool versions                                                      |
| `evidence/stage-1/database-baseline.log`        | Role, ownership, RLS, Alembic                                      |
| `evidence/stage-1/database-baseline-extra.log`  | Role absence and zero row counts                                   |
| `evidence/stage-1/alembic-current.log`          | Migration head                                                     |
| `evidence/stage-1/compose-config.log`           | Compose schema validation                                          |
| `evidence/stage-1/backend-baseline.log`         | Pre-lock backend gates                                             |
| `evidence/stage-1/frontend-baseline.log`        | Pre-lock frontend gates                                            |
| `evidence/stage-1/playwright-baseline.log`      | Pre-lock browser E2E                                               |
| `evidence/stage-1/dependency-lock.txt`          | Lockfile hashes and resolved versions                              |
| `evidence/stage-1/dependency-frozen-check.log`  | Frozen installs and version smoke                                  |
| `evidence/stage-1/backend-post-lock.log`        | Post-lock backend gates                                            |
| `evidence/stage-1/frontend-post-lock.log`       | Post-lock frontend gates, including the temporary Prettier finding |
| `evidence/stage-1/playwright-post-lock.log`     | Post-lock browser E2E                                              |
| `evidence/stage-1/compose-ps-after-stop.log`    | Containers stopped at handoff                                      |
| `evidence/stage-1/working-tree-after-stage.txt` | Final scope check                                                  |
| `evidence/stage-1/consistency-check.txt`        | Final OpenSpec/link/consistency checks                             |
