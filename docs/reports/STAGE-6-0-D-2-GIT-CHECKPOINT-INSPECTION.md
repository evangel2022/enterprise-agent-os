# EAOS Stage 6.0-D.2 — Git Checkpoint Inspection

- **Repository:** `E:\openSpec\enterprise-agent-os`
- **Mode:** read-only inspection
- **Git writes:** NONE (`add`, `commit`, `reset`, `clean`, `stash`, `checkout` all not executed)
- **Database/API/config changes:** NONE
- **Inspection artifact:** this report only

Labels: **FACT**, **INFERENCE**, **TODO**.

## Required Output

```text
CURRENT_BRANCH = master
CURRENT_HEAD = 855028cd12918d5f3fea4ec1bd6681686814e917
DIRTY_FILES_COUNT = 70
UNTRACKED_FILES_COUNT = 230
D2_FILES_COUNT = 28
SENSITIVE_FILES = []
D2_COMMIT_CANDIDATES = 28 D2-delta files; requires 15 D1 prerequisites for a runnable checkpoint
NON_D2_CHANGES = 62 tracked dirty + 210 untracked files (272 total)
GIT_CHECKPOINT_READY = NO
```

Counts were measured **before** this report was created. This report becomes one additional untracked
file after creation.

## 1. Repository Position

**FACT:**

```text
Branch: master
HEAD:   855028cd12918d5f3fea4ec1bd6681686814e917
```

No branch switch, reset, checkout, clean, stash, add, or commit was performed.

## 2. Status Summary

**FACT:**

```text
git status --short entries: 287
Tracked modified:            68
Tracked deleted:              2
Tracked dirty total:         70
Untracked status entries:   217
Untracked files:            230
Total uncommitted paths:    300
```

The difference between 217 untracked status entries and 230 untracked files is caused by Git collapsing
untracked directories in `git status --short` while `git ls-files --others --exclude-standard` lists every
file.

`git diff --cached --stat` is empty:

```text
STAGED = NONE
```

## 3. D2 File Ownership

**FACT:** D2 delta consists of **28 files**:

- 8 tracked files with unstaged modifications;
- 20 untracked files (source/tests/migration/reports/screenshots).

### D2 source/config/tests — 16

```text
M  backend/app/core/config.py
?? backend/app/domain/agent_config.py
M  backend/app/domain/models.py
?? backend/app/runtime/base.py
?? backend/app/runtime/deterministic.py
?? backend/app/runtime/deepseek.py
?? backend/app/runtime/factory.py
?? backend/app/services/execution_service.py
?? backend/app/schemas/execution_runs.py
?? backend/app/api/routes/execution.py
?? backend/migrations/versions/20261108_0011_deepseek_runtime_metadata.py
?? backend/tests/test_agent_config.py
?? backend/tests/test_deepseek_runtime.py
?? backend/tests/test_execution_runtime.py
M  .env.example
?? scripts/lib/api-environment.ps1
```

The complete 28-file list is in Section 4.

### D2 Console/API client — 5

```text
M  packages/api-client/src/schemas.ts
M  apps/console/src/pages/agent-detail-page.tsx
M  apps/console/src/pages/runs-traces-page.tsx
M  apps/console/src/pages/agents-page.test.tsx
M  apps/console/src/lib/api-client.test.ts
```

### D2 reports — 5

```text
?? docs/reports/STAGE-6-0-D-2-DEEPSEEK-RUNTIME.md
?? docs/reports/STAGE-6-0-D-2-R1-REAL-DEEPSEEK-VERIFICATION.md
?? docs/reports/STAGE-6-0-D-2-R2-A-CREDENTIAL-PROVISIONING-PREP.md
?? docs/reports/STAGE-6-0-D-2-R2-B-CREDENTIAL-INJECTION.md
?? docs/reports/STAGE-6-0-D-2-R2-C-REAL-DEEPSEEK-EXECUTION.md
```

### D2 screenshots — 2

```text
?? docs/screenshots/stage6-0d2-deepseek-failed-no-key.png
?? docs/screenshots/stage6-0d2-r2c-real-deepseek.png
```

**FACT:** all five D2 reports and both D2 screenshots are **untracked**. None is currently tracked by
Git.

## 4. D2 Commit Candidates

The 28 D2-delta files are:

```text
M  backend/app/core/config.py
?? backend/app/domain/agent_config.py
M  backend/app/domain/models.py
?? backend/app/runtime/base.py
?? backend/app/runtime/deterministic.py
?? backend/app/runtime/deepseek.py
?? backend/app/runtime/factory.py
?? backend/app/services/execution_service.py
?? backend/app/schemas/execution_runs.py
?? backend/app/api/routes/execution.py
?? backend/migrations/versions/20261108_0011_deepseek_runtime_metadata.py
?? backend/tests/test_agent_config.py
?? backend/tests/test_deepseek_runtime.py
?? backend/tests/test_execution_runtime.py
M  .env.example
?? scripts/lib/api-environment.ps1
M  packages/api-client/src/schemas.ts
M  apps/console/src/pages/agent-detail-page.tsx
M  apps/console/src/pages/runs-traces-page.tsx
M  apps/console/src/pages/agents-page.test.tsx
M  apps/console/src/lib/api-client.test.ts
?? docs/reports/STAGE-6-0-D-2-DEEPSEEK-RUNTIME.md
?? docs/reports/STAGE-6-0-D-2-R1-REAL-DEEPSEEK-VERIFICATION.md
?? docs/reports/STAGE-6-0-D-2-R2-A-CREDENTIAL-PROVISIONING-PREP.md
?? docs/reports/STAGE-6-0-D-2-R2-B-CREDENTIAL-INJECTION.md
?? docs/reports/STAGE-6-0-D-2-R2-C-REAL-DEEPSEEK-EXECUTION.md
?? docs/screenshots/stage6-0d2-deepseek-failed-no-key.png
?? docs/screenshots/stage6-0d2-r2c-real-deepseek.png
```

### D1 prerequisites not in the 28-file D2 delta

**FACT:** a D2-only checkpoint is not runnable/self-contained because the D1 feature baseline remains
uncommitted. Required untracked/modified prerequisites include:

```text
M  backend/app/api/router.py
?? backend/app/api/pagination.py
?? backend/app/core/rbac.py
?? backend/app/domain/pagination.py
?? backend/app/repositories/execution_run_repository.py
?? backend/app/runtime/__init__.py
?? backend/migrations/versions/20261108_0008_execution_runs.py
?? backend/migrations/versions/20261108_0009_exec_ts_grants.py
?? backend/migrations/versions/20261108_0010_exec_run_insert_grant.py
?? backend/tests/test_rbac.py
M  backend/tests/test_tenancy.py
?? backend/tests/test_agent_api.py
M  apps/console/src/lib/queries.ts
M  packages/api-client/src/client.ts
M  packages/api-client/src/index.ts
```

**INFERENCE:** a checkpoint that excludes these 15 paths would not include the D1 execution API,
runtime persistence, migrations, RBAC, or client methods that D2 depends on. They should be part of a
D1+D2 checkpoint, or a prior D1 checkpoint should be created first.

## 5. Non-D2 Changes

**FACT:** excluding the 28 D2 files, the worktree still contains:

```text
62 tracked modified/deleted non-D2 files
210 untracked non-D2 files
272 non-D2 files total
```

These include earlier C.2 / D.1 / unrelated documentation and configuration work. Examples:

```text
M  README.md
M  docs/ADR/*
M  docs/ARCHITECTURE.md
M  docs/DEVELOPMENT.md
M  backend/app/api/deps.py
M  backend/app/api/routes/agents.py
M  backend/app/core/tenancy.py
M  backend/app/schemas/agents.py
M  backend/app/services/health.py
M  backend/tests/test_config.py
M  apps/console/src/App.tsx
M  apps/console/src/components/layout/topbar.tsx
M  apps/console/src/pages/agents-page.tsx
M  apps/console/src/features/agents/*
M  packages/api-client/src/client.ts
...
```

The complete authoritative list is in Appendix A (`git status --short`) and Appendix B (all untracked
files).

## 6. Sensitive File Check

### Filename scan

**FACT:**

```text
No .env file is in the pending Git status.
.env exists locally but is ignored by .gitignore:2 and is NOT tracked.
No api.env is inside the repository.
The protected api.env exists outside the repository at:
C:\ProgramData\EAOS\config\api.env
No private-key/certificate filename appears in pending status:
  *.pem, *.key, *.crt, *.cer, *.der, *.pfx, *.p12, id_rsa, id_ed25519
```

`SENSITIVE_FILES = []`.

### Content pattern scan

**FACT:** 298 candidate paths were scanned; 277 text files were inspected and 21 binary/non-text files
were skipped. Only metadata/path/count output was produced; no matching values were printed.

Three regex hits were investigated and classified as non-secret false positives:

```text
.env.example
  -> empty DeepSeek placeholder, no value

backend/tests/test_deepseek_runtime.py
  -> code variable assignment in test setup; test identifier, not a credential

docs/reports/STAGE-6-0-D-2-R2-B-CREDENTIAL-INJECTION.md
  -> quoted PowerShell guard fragment containing the environment-variable name
```

No actual API key, bearer token, private key, or certificate was found in the pending paths. The
protected `api.env` is outside Git and was not treated as a commit candidate.

**FACT:** `.env.example` is modified and contains an **empty** placeholder:

```text
DEEPSEEK_API_KEY=
```

No secret value is present in that template.

## 7. Reports and Screenshots Tracking

**FACT:**

```text
D2_DEEPSEEK_RUNTIME_REPORT_TRACKED = NO
D2_R1_REPORT_TRACKED = NO
D2_R2_A_REPORT_TRACKED = NO
D2_R2_B_REPORT_TRACKED = NO
D2_R2_C_REPORT_TRACKED = NO
D2_FAILED_NO_KEY_SCREENSHOT_TRACKED = NO
D2_REAL_RUN_SCREENSHOT_TRACKED = NO
```

All are currently untracked and would require explicit inclusion in any future checkpoint.

## 8. Git Checkpoint Readiness

```text
GIT_CHECKPOINT_READY = NO
```

Reasons:

1. D1 and D2 are mixed in one uncommitted worktree; D1 has never been checkpointed.
2. A D2-only add would omit 15 D1 prerequisites and would not reproduce the working feature.
3. There are 272 non-D2 dirty/untracked paths from earlier stages and unrelated content.
4. D2 reports and screenshots are untracked.
5. No staged files exist; nothing has been selected for commit.
6. CTO has not approved a checkpoint scope.

No `git add` or commit was performed. The safe next action is CTO review of scope: decide whether to
checkpoint D1+D2 together, create a D1 baseline first, and explicitly exclude unrelated worktree changes.

## 9. No-Write Confirmation

```text
git add:       NOT RUN
git commit:    NOT RUN
git reset:     NOT RUN
git clean:     NOT RUN
git stash:     NOT RUN
git checkout:  NOT RUN
File edits:    NONE except this report
Database:      NOT MODIFIED
API config:    NOT MODIFIED
Secrets:       NOT READ OR OUTPUT
```

## Appendix A — Full `git status --short`

```text
 M .env.example
 M .github/workflows/ci.yml
 M README.md
 M apps/console/playwright.config.ts
 M apps/console/src/App.tsx
 M apps/console/src/components/layout/app-shell.tsx
 M apps/console/src/components/layout/sidebar.tsx
 M apps/console/src/components/layout/topbar.tsx
 M apps/console/src/features/agents/agent-filters.test.ts
 M apps/console/src/features/agents/agent-filters.ts
 M apps/console/src/features/agents/presentation.ts
 M apps/console/src/lib/api-client.test.ts
 M apps/console/src/lib/queries.ts
 M apps/console/src/main.tsx
 M apps/console/src/pages/agent-detail-page.tsx
 M apps/console/src/pages/agents-page.test.tsx
 M apps/console/src/pages/agents-page.tsx
 M apps/console/src/pages/overview-page.tsx
 M apps/console/src/pages/runs-traces-page.tsx
 M apps/console/src/pages/settings-page.tsx
 M apps/console/src/test/fixtures.ts
 M apps/console/src/test/render.tsx
 M apps/console/src/vite-env.d.ts
 M backend/.python-version
 M backend/README.md
 M backend/app/api/deps.py
 M backend/app/api/router.py
 M backend/app/api/routes/agents.py
 M backend/app/api/routes/me.py
 M backend/app/core/config.py
 M backend/app/core/database.py
 M backend/app/core/middleware.py
 M backend/app/core/security.py
 M backend/app/core/tenancy.py
 M backend/app/domain/models.py
 M backend/app/main.py
 M backend/app/schemas/agents.py
 M backend/app/schemas/me.py
 D backend/app/services/agents.py
 M backend/app/services/health.py
 M backend/migrations/env.py
 M backend/pyproject.toml
 M backend/tests/conftest.py
 D backend/tests/test_agents.py
 M backend/tests/test_config.py
 M backend/tests/test_errors.py
 M backend/tests/test_health.py
 M backend/tests/test_me.py
 M backend/tests/test_tenancy.py
 M backend/uv.lock
 M docker-compose.yml
 M docs/ADR/0003-api-contract-and-health.md
 M docs/ADR/0008-tenant-isolation-and-rls.md
 M docs/ADR/0009-persistent-agent-registry.md
 M docs/ARCHITECTURE.md
 M docs/DEVELOPMENT.md
 M docs/VERIFICATION.md
 M openspec/changes/phase-1-b-identity-tenancy-registry/design.md
 M openspec/changes/phase-1-b-identity-tenancy-registry/proposal.md
 M openspec/changes/phase-1-b-identity-tenancy-registry/specs/agent-registry/spec.md
 M openspec/changes/phase-1-b-identity-tenancy-registry/specs/identity-authentication/spec.md
 M openspec/changes/phase-1-b-identity-tenancy-registry/specs/tenant-isolation/spec.md
 M openspec/changes/phase-1-b-identity-tenancy-registry/tasks.md
 M openspec/specs/phase-1-a-foundation/spec.md
 M packages/api-client/src/client.ts
 M packages/api-client/src/index.ts
 M packages/api-client/src/schemas.ts
 M scripts/bootstrap.ps1
 M scripts/dev-api.ps1
 M scripts/e2e.ps1
?? apps/console/src/auth/
?? apps/console/src/components/agents/agent-edit-form.test.ts
?? apps/console/src/components/agents/agent-edit-form.tsx
?? apps/console/src/components/agents/agent-reason-form.tsx
?? apps/console/src/components/auth/
?? apps/console/src/lib/auth-fetch.test.ts
?? apps/console/src/lib/auth-fetch.ts
?? apps/console/src/pages/agents-page.error.test.tsx
?? apps/console/src/pages/login-page.test.tsx
?? apps/console/src/pages/login-page.tsx
?? apps/console/src/pages/new-agent-page.test.ts
?? apps/console/src/pages/new-agent-page.tsx
?? apps/console/src/tenants/
?? backend/app/api/etag.py
?? backend/app/api/pagination.py
?? backend/app/api/routes/execution.py
?? backend/app/core/database_security.py
?? backend/app/core/rbac.py
?? backend/app/core/uow.py
?? backend/app/domain/agent_config.py
?? backend/app/domain/agent_lifecycle.py
?? backend/app/domain/exceptions.py
?? backend/app/domain/pagination.py
?? backend/app/repositories/agent_event_repository.py
?? backend/app/repositories/agent_repository.py
?? backend/app/repositories/execution_run_repository.py
?? backend/app/runtime/
?? backend/app/schemas/execution_runs.py
?? backend/app/services/agent_service.py
?? backend/app/services/dev_provisioning.py
?? backend/app/services/execution_service.py
?? backend/app/services/membership_resolver.py
?? backend/app/services/tenant_discovery.py
?? backend/migrations/versions/20261105_0004_membership_lifecycle_rbac.py
?? backend/migrations/versions/20261105_0005_tenant_rls_grants.py
?? backend/migrations/versions/20261105_0006_agent_registry.py
?? backend/migrations/versions/20261105_0007_agent_rls_grants.py
?? backend/migrations/versions/20261108_0008_execution_runs.py
?? backend/migrations/versions/20261108_0009_exec_ts_grants.py
?? backend/migrations/versions/20261108_0010_exec_run_insert_grant.py
?? backend/migrations/versions/20261108_0011_deepseek_runtime_metadata.py
?? backend/tests/test_agent_api.py
?? backend/tests/test_agent_api_etag.py
?? backend/tests/test_agent_api_pagination.py
?? backend/tests/test_agent_api_schemas.py
?? backend/tests/test_agent_config.py
?? backend/tests/test_agent_lifecycle.py
?? backend/tests/test_agent_service.py
?? backend/tests/test_credential_wiring.py
?? backend/tests/test_deepseek_runtime.py
?? backend/tests/test_dev_provisioning.py
?? backend/tests/test_execution_runtime.py
?? backend/tests/test_membership_resolver.py
?? backend/tests/test_postgres_f2.py
?? backend/tests/test_postgres_harness.py
?? backend/tests/test_rbac.py
?? backend/tests/test_startup_guard.py
?? backend/tests/test_tenant_discovery.py
?? docs/ADR/0010-membership-resolver.md
?? docs/ADR/0011-rbac.md
?? docs/ADR/0012-membership-lifecycle.md
?? docs/ADR/0013-tenant-selection.md
?? docs/ADR/0014-runtime-credential-separation.md
?? docs/ADR/0015-python-313-security-exception.md
?? docs/ADR/0016-postgresql-test-harness.md
?? docs/ADR/README.md
?? docs/AGENT-REGISTRY-API.md
?? docs/KEYCLOAK-DEVELOPMENT.md
?? docs/reports/EAOS-R28-DESIGN-REVIEW.md
?? docs/reports/EAOS-R28-DESIGN-REVISION-1.md
?? docs/reports/EAOS-R28-DESIGN-REVISION-10.md
?? docs/reports/EAOS-R28-DESIGN-REVISION-11.md
?? docs/reports/EAOS-R28-DESIGN-REVISION-12.md
?? docs/reports/EAOS-R28-DESIGN-REVISION-13.md
?? docs/reports/EAOS-R28-DESIGN-REVISION-14.md
?? docs/reports/EAOS-R28-DESIGN-REVISION-2.md
?? docs/reports/EAOS-R28-DESIGN-REVISION-3.md
?? docs/reports/EAOS-R28-DESIGN-REVISION-4.md
?? docs/reports/EAOS-R28-DESIGN-REVISION-5.md
?? docs/reports/EAOS-R28-DESIGN-REVISION-6.md
?? docs/reports/EAOS-R28-DESIGN-REVISION-7.md
?? docs/reports/EAOS-R28-DESIGN-REVISION-8.md
?? docs/reports/EAOS-R28-DESIGN-REVISION-9.md
?? docs/reports/PHASE-1B-OVERALL-ARCHITECTURE-SECURITY-REVIEW.md
?? docs/reports/PHASE-1B-STAGE-4-CONDITION-CLOSURE-REPORT.md
?? docs/reports/PHASE-1B-STAGE-4-DATABASE-SECURITY-REVIEW.md
?? docs/reports/PHASE-1B-STAGE-4-FINAL-SECURITY-REVIEW.md
?? docs/reports/PHASE-1B-STAGE-4-IMPLEMENTATION-REPORT.md
?? docs/reports/PHASE-1B-STAGE-4-TASK-4.5-RBAC-RUNTIME-IMPLEMENTATION-REPORT.md
?? docs/reports/PHASE-1B-STAGE-4-TASK-4.6-CROSS-TENANT-SECURITY-IMPLEMENTATION-REPORT.md
?? docs/reports/PHASE-1B-STAGE-4-TASKS-4.3-4.4-IMPLEMENTATION-REPORT.md
?? docs/reports/PHASE-1B-STAGE-5-1-IMPLEMENTATION-REPORT.md
?? docs/reports/PHASE-1B-STAGE-5-2-IMPLEMENTATION-REPORT.md
?? docs/reports/PHASE-1B-STAGE-5-3-IMPLEMENTATION-REPORT.md
?? docs/reports/PHASE-1B-STAGE-5-3-RBAC-AMENDMENT-REPORT.md
?? docs/reports/PHASE-1B-STAGE-5-4-IMPLEMENTATION-REPORT.md
?? docs/reports/PHASE-1B-STAGE-5-5-CLOSURE-REPORT.md
?? docs/reports/PHASE-1B-STAGE-5-5-PREFLIGHT-REPORT.md
?? docs/reports/PHASE-1B-STAGE-5-6-IMPLEMENTATION-REPORT.md
?? docs/reports/PHASE-1B-STAGE-5-7-IMPLEMENTATION-REPORT.md
?? docs/reports/PHASE-1B-STAGE-5-ARCHITECTURE-REVIEW.md
?? docs/reports/PHASE-1B-STAGE-6-0-H2-HOST-ISOLATION-REVIEW.md
?? docs/reports/PHASE-1B-STAGE-6-0-H2-P1-PYTHON-IMAGE-PROVENANCE.md
?? docs/reports/PHASE-1B-STAGE-6-0-H2-P1-R1-OFFICIAL-IMAGE-PROVENANCE-CLOSURE.md
?? docs/reports/PHASE-1B-STAGE-6-0-H2-P1-R2-OFFICIAL-SOURCE-BINDING-AND-ATTESTATION-AUDIT.md
?? docs/reports/PHASE-1B-STAGE-6-0-H2-P1-R3-CURRENT-PYTHON-IMAGE-AUDIT.md
?? docs/reports/PHASE-1B-STAGE-6-0-H2-P1-R4-ECR-IMAGE-RISK-ACCEPTANCE.md
?? docs/reports/PHASE-1B-STAGE-6-0-H2-P2-A-LINUX-CP313-WHEEL-AUDIT.md
?? docs/reports/PHASE-1B-STAGE-6-0-H2-P2-B-LINUX-CP313-WHEEL-ACQUISITION.md
?? docs/reports/PHASE-1B-STAGE-6-0-H2-P2-C-OFFLINE-INSTALL-VERIFICATION.md
?? docs/reports/PHASE-1B-STAGE-6-0-H2-P2-C-R1-IMPORT-MAPPING-DIAGNOSTIC.md
?? docs/reports/PHASE-1B-STAGE-6-0-H2-R1-IMPLEMENTATION-REPORT.md
?? docs/reports/PHASE-1B-STAGE-6-0-H2-R17-A-ELEVATED-READONLY-EVIDENCE.md
?? docs/reports/PHASE-1B-STAGE-6-0-H2-R17-B-CONFIGURATION-WIRING-AUDIT.md
?? docs/reports/PHASE-1B-STAGE-6-0-H2-R17-READINESS-ASSESSMENT.md
?? docs/reports/PHASE-1B-STAGE-6-0-H2-R18-IDENTITY-ISOLATION-DESIGN.md
?? docs/reports/PHASE-1B-STAGE-6-0-H2-R19-RUNTIME-IDENTITY-ADR.md
?? docs/reports/PHASE-1B-STAGE-6-0-H2-R20-MIGRATION-PRIVILEGE-FEASIBILITY.md
?? docs/reports/PHASE-1B-STAGE-6-0-H2-R21-DISPOSABLE-PG-EXPERIMENT.md
?? docs/reports/PHASE-1B-STAGE-6-0-H2-R22-MIGRATION-REMEDIATION-DESIGN.md
?? docs/reports/PHASE-1B-STAGE-6-0-H2-R23-RLS-GUARD-DESIGN-CLOSURE.md
?? docs/reports/PHASE-1B-STAGE-6-0-H2-R2A-IMPLEMENTATION-REPORT.md
?? docs/reports/PHASE-1B-STAGE-6-0-H2-R2B-0-ELEVATED-PREFLIGHT-RETRY2.md
?? docs/reports/PHASE-1B-STAGE-6-0-H2-R2B-0-ELEVATED-PREFLIGHT.md
?? docs/reports/PHASE-1B-STAGE-6-0-H2-R2B-0-PREFLIGHT.md
?? docs/reports/PHASE-1B-STAGE-6-0-H2-R2B-1-IDENTITY-PROVISIONING.md
?? docs/reports/PHASE-1B-STAGE-6-0-H2-R2B-1A-2-API-IDENTITY-REMEDIATION.md
?? docs/reports/PHASE-1B-STAGE-6-0-H2-R2B-1A-API-IDENTITY-REMEDIATION.md
?? docs/reports/PHASE-1B-STAGE-6-0-H2-R2B-1B-1-MIGRATION-IDENTITY-REMEDIATION.md
?? docs/reports/PHASE-1B-STAGE-6-0-H2-R2B-1B-MIGRATION-IDENTITY-PROVISIONING.md
?? docs/reports/PHASE-1B-STAGE-6-0-H2-R2B-2A-1-CREDENTIAL-ISOLATION-DESIGN-REVISION.md
?? docs/reports/PHASE-1B-STAGE-6-0-H2-R2B-2A-2-DESIGN-CORRECTION.md
?? docs/reports/PHASE-1B-STAGE-6-0-H2-R2B-2A-3-REPLACEFILE-DACL-DESIGN-CORRECTION.md
?? docs/reports/PHASE-1B-STAGE-6-0-H2-R2B-2A-CREDENTIAL-ISOLATION-DESIGN.md
?? docs/reports/PHASE-1B-STAGE-6-0-H2-R2B-2B-1-CREDENTIAL-ISOLATION-IMPLEMENTATION.md
?? docs/reports/PHASE-1B-STAGE-6-0-H2-R2B-2B-2-CONFIGURATION-WIRING.md
?? docs/reports/PHASE-1B-STAGE-6-0-H2-R2B-2B-3-LIVE-IDENTITY-VALIDATION.md
?? docs/reports/PHASE-1B-STAGE-6-0-H2-R2B-2B-4-LOGON-FAILURE-DIAGNOSTIC.md
?? docs/reports/PHASE-1B-STAGE-6-0-H2-R2B-2B-5-API-IDENTITY-LIVE-PROBE.md
?? docs/reports/PHASE-1B-STAGE-6-0-H2-R2B-2B-6-MIGRATION-IDENTITY-LIVE-PROBE.md
?? docs/reports/PHASE-1B-STAGE-6-0-H2-R2B-2B-6A-DIRECT-PYTHON-LOADER-PROBE.md
?? docs/reports/PHASE-1B-STAGE-6-0-H2-R2B-2B-6B-MIGRATION-RUNTIME-DESIGN-AUDIT.md
?? docs/reports/PHASE-1B-STAGE-6-0-H2-R2B-2B-6C-DECISION-2-FINAL-CANDIDATES.md
?? docs/reports/PHASE-1B-STAGE-6-0-H2-R2B-2B-6C-DECISION-AUDIT.md
?? docs/reports/PHASE-1B-STAGE-6-0-H2-R2B-2B-6C-INFRA-PREFLIGHT.md
?? docs/reports/PHASE-1B-STAGE-6-0-H2-R2B-2B-6C-PRE-DEPLOYMENT-PREFLIGHT.md
?? docs/reports/PHASE-1B-STAGE-6-0-H2-R2B-2B-6C-PY313-PG-VALIDATION-R1.md
?? docs/reports/PHASE-1B-STAGE-6-0-H2-R2B-2B-6C-PY313-POSTGRES-VALIDATION.md
?? docs/reports/PHASE-1B-STAGE-6-0-H2-R2B-2B-6C-PY313-PROJECT-MIGRATION.md
?? docs/reports/PHASE-1B-STAGE-6-0-H2-R2B-2B-6C-PY313-TEST-RUNTIME-PREPARATION-R3.md
?? docs/reports/PHASE-1B-STAGE-6-0-H2-R2B-2B-6C-PY313-TOPOLOGY-FEASIBILITY-R2.md
?? docs/reports/PHASE-1B-STAGE-6-0-H2-R3-D-POSTGRES-TEST-CONTRACT-DESIGN.md
?? docs/reports/PHASE-1B-STAGE-6-0-H2-R3-E-POSTGRES-TEST-HARNESS-FINAL-DESIGN.md
?? docs/reports/PHASE-1B-STAGE-6-0-H2-R3-F1-POSTGRES-HARNESS-IMPLEMENTATION.md
?? docs/reports/PHASE-1B-STAGE-6-0-H2-R3-F2-POSTGRESQL-INTEGRATION-VERIFICATION.md
?? docs/reports/PHASE-1B-STAGE-6-0-H2-R3-F2-TX1-TRANSACTION-FIX.md
?? docs/reports/PHASE-1B-STAGE-6-0-H2-R3-MIGRATION-RUNTIME-DIAGNOSIS.md
?? docs/reports/PHASE-1B-STAGE-6-0-H2-R4-A-WINDOWS-RUNTIME-ARTIFACT-AUDIT.md
?? docs/reports/PHASE-1B-STAGE-6-0-H2-R4-A2-PYTHON314-WINDOWS-FEASIBILITY.md
?? docs/reports/PHASE-1B-STAGE-6-0-H2-R4-A3-PY31317-SECURITY-EXCEPTION-ASSESSMENT.md
?? docs/reports/PHASE-1B-STAGE-6-0-H2-R4-B0-DEPLOYMENT-PREFLIGHT.md
?? docs/reports/PHASE-1B-STAGE-6-0-H2-R4-B0-WHEEL-MANIFEST.csv
?? docs/reports/PHASE-1B-STAGE-6-0-H2-R4-B1-TRUST-NETWORK-EVIDENCE-CLOSURE.md
?? docs/reports/PHASE-1B-STAGE-6-0-H2-R4-B2-R2-DEDICATED-VM-FEASIBILITY.md
?? docs/reports/PHASE-1B-STAGE-6-0-H2-R4-B2-R3-PRIVATE-VSWITCH-ARCHITECTURE.md
?? docs/reports/PHASE-1B-STAGE-6-0-H2-R4-B2-SECURITY-IMPLEMENTATION-PLAN.md
?? docs/reports/PHASE-1B-STAGE-6-0-IMPLEMENTATION-REPORT.md
?? docs/reports/STAGE-6-0-D-0-RUNTIME-CAPABILITY-REVIEW.md
?? docs/reports/STAGE-6-0-D-1-EXECUTION-MVP.md
?? docs/reports/STAGE-6-0-D-2-DEEPSEEK-RUNTIME.md
?? docs/reports/STAGE-6-0-D-2-GIT-CHECKPOINT-INSPECTION.md
?? docs/reports/STAGE-6-0-D-2-R1-REAL-DEEPSEEK-VERIFICATION.md
?? docs/reports/STAGE-6-0-D-2-R2-A-CREDENTIAL-PROVISIONING-PREP.md
?? docs/reports/STAGE-6-0-D-2-R2-B-CREDENTIAL-INJECTION.md
?? docs/reports/STAGE-6-0-D-2-R2-C-REAL-DEEPSEEK-EXECUTION.md
?? docs/screenshots/stage6-0a-login.png
?? docs/screenshots/stage6-0a1-authenticated.png
?? docs/screenshots/stage6-0a1-login.png
?? docs/screenshots/stage6-0a1-logout.png
?? docs/screenshots/stage6-0a2-authenticated.png
?? docs/screenshots/stage6-0b-authenticated.png
?? docs/screenshots/stage6-0b1-agents-empty.png
?? docs/screenshots/stage6-0b1-overview-empty.png
?? docs/screenshots/stage6-0c1-agent-disabled.png
?? docs/screenshots/stage6-0c1-agent-list.png
?? docs/screenshots/stage6-0c2-agent-list.png
?? docs/screenshots/stage6-0c2-events.png
?? docs/screenshots/stage6-0d1-execution.png
?? docs/screenshots/stage6-0d1-runs-page.png
?? docs/screenshots/stage6-0d2-deepseek-failed-no-key.png
?? docs/screenshots/stage6-0d2-r2c-real-deepseek.png
?? openspec/changes/phase-1-b-identity-tenancy-registry/evidence/stage-5/
?? openspec/changes/phase-1-b-identity-tenancy-registry/evidence/stage-6/
?? scripts/examples/
?? scripts/lib/
?? scripts/provision-dev-identity.ps1
?? scripts/provision-stage5-7-dev-tenant.ps1
?? scripts/verify-stage4-context.ps1
?? scripts/verify-stage4-context.py
?? scripts/verify-stage4-cross-tenant.ps1
?? scripts/verify-stage4-cross-tenant.py
?? scripts/verify-stage4-rls.ps1
?? scripts/verify-stage4-runtime-role.ps1
?? scripts/verify-stage4-runtime-role.py
?? scripts/verify-stage5-1-schema.ps1
?? scripts/verify-stage5-1-schema.py
?? scripts/verify-stage5-2-rls.ps1
?? scripts/verify-stage5-2-rls.py
?? scripts/verify-stage5-3.ps1
?? scripts/verify-stage5-3.py
?? scripts/verify-stage5-4-api.ps1
?? scripts/verify-stage5-4-api.py
?? scripts/verify-stage5-6.ps1
?? scripts/verify-stage5-6.py
?? scripts/verify-stage5-7.ps1
?? scripts/verify-stage5-7.py
?? scripts/verify-stage6-0.ps1
?? scripts/verify-stage6-0.py
```

## Appendix B — All untracked files

```text
apps/console/src/auth/auth-gate.test.tsx
apps/console/src/auth/auth-gate.tsx
apps/console/src/auth/auth-session.tsx
apps/console/src/auth/oidc.test.ts
apps/console/src/auth/oidc.ts
apps/console/src/auth/session-notice.ts
apps/console/src/components/agents/agent-edit-form.test.ts
apps/console/src/components/agents/agent-edit-form.tsx
apps/console/src/components/agents/agent-reason-form.tsx
apps/console/src/components/auth/user-menu.test.tsx
apps/console/src/components/auth/user-menu.tsx
apps/console/src/lib/auth-fetch.test.ts
apps/console/src/lib/auth-fetch.ts
apps/console/src/pages/agents-page.error.test.tsx
apps/console/src/pages/login-page.test.tsx
apps/console/src/pages/login-page.tsx
apps/console/src/pages/new-agent-page.test.ts
apps/console/src/pages/new-agent-page.tsx
apps/console/src/tenants/tenant-context.test.tsx
apps/console/src/tenants/tenant-context.tsx
backend/app/api/etag.py
backend/app/api/pagination.py
backend/app/api/routes/execution.py
backend/app/core/database_security.py
backend/app/core/rbac.py
backend/app/core/uow.py
backend/app/domain/agent_config.py
backend/app/domain/agent_lifecycle.py
backend/app/domain/exceptions.py
backend/app/domain/pagination.py
backend/app/repositories/agent_event_repository.py
backend/app/repositories/agent_repository.py
backend/app/repositories/execution_run_repository.py
backend/app/runtime/__init__.py
backend/app/runtime/base.py
backend/app/runtime/deepseek.py
backend/app/runtime/deterministic.py
backend/app/runtime/factory.py
backend/app/schemas/execution_runs.py
backend/app/services/agent_service.py
backend/app/services/dev_provisioning.py
backend/app/services/execution_service.py
backend/app/services/membership_resolver.py
backend/app/services/tenant_discovery.py
backend/migrations/versions/20261105_0004_membership_lifecycle_rbac.py
backend/migrations/versions/20261105_0005_tenant_rls_grants.py
backend/migrations/versions/20261105_0006_agent_registry.py
backend/migrations/versions/20261105_0007_agent_rls_grants.py
backend/migrations/versions/20261108_0008_execution_runs.py
backend/migrations/versions/20261108_0009_exec_ts_grants.py
backend/migrations/versions/20261108_0010_exec_run_insert_grant.py
backend/migrations/versions/20261108_0011_deepseek_runtime_metadata.py
backend/tests/test_agent_api.py
backend/tests/test_agent_api_etag.py
backend/tests/test_agent_api_pagination.py
backend/tests/test_agent_api_schemas.py
backend/tests/test_agent_config.py
backend/tests/test_agent_lifecycle.py
backend/tests/test_agent_service.py
backend/tests/test_credential_wiring.py
backend/tests/test_deepseek_runtime.py
backend/tests/test_dev_provisioning.py
backend/tests/test_execution_runtime.py
backend/tests/test_membership_resolver.py
backend/tests/test_postgres_f2.py
backend/tests/test_postgres_harness.py
backend/tests/test_rbac.py
backend/tests/test_startup_guard.py
backend/tests/test_tenant_discovery.py
docs/ADR/0010-membership-resolver.md
docs/ADR/0011-rbac.md
docs/ADR/0012-membership-lifecycle.md
docs/ADR/0013-tenant-selection.md
docs/ADR/0014-runtime-credential-separation.md
docs/ADR/0015-python-313-security-exception.md
docs/ADR/0016-postgresql-test-harness.md
docs/ADR/README.md
docs/AGENT-REGISTRY-API.md
docs/KEYCLOAK-DEVELOPMENT.md
docs/reports/EAOS-R28-DESIGN-REVIEW.md
docs/reports/EAOS-R28-DESIGN-REVISION-1.md
docs/reports/EAOS-R28-DESIGN-REVISION-10.md
docs/reports/EAOS-R28-DESIGN-REVISION-11.md
docs/reports/EAOS-R28-DESIGN-REVISION-12.md
docs/reports/EAOS-R28-DESIGN-REVISION-13.md
docs/reports/EAOS-R28-DESIGN-REVISION-14.md
docs/reports/EAOS-R28-DESIGN-REVISION-2.md
docs/reports/EAOS-R28-DESIGN-REVISION-3.md
docs/reports/EAOS-R28-DESIGN-REVISION-4.md
docs/reports/EAOS-R28-DESIGN-REVISION-5.md
docs/reports/EAOS-R28-DESIGN-REVISION-6.md
docs/reports/EAOS-R28-DESIGN-REVISION-7.md
docs/reports/EAOS-R28-DESIGN-REVISION-8.md
docs/reports/EAOS-R28-DESIGN-REVISION-9.md
docs/reports/PHASE-1B-OVERALL-ARCHITECTURE-SECURITY-REVIEW.md
docs/reports/PHASE-1B-STAGE-4-CONDITION-CLOSURE-REPORT.md
docs/reports/PHASE-1B-STAGE-4-DATABASE-SECURITY-REVIEW.md
docs/reports/PHASE-1B-STAGE-4-FINAL-SECURITY-REVIEW.md
docs/reports/PHASE-1B-STAGE-4-IMPLEMENTATION-REPORT.md
docs/reports/PHASE-1B-STAGE-4-TASK-4.5-RBAC-RUNTIME-IMPLEMENTATION-REPORT.md
docs/reports/PHASE-1B-STAGE-4-TASK-4.6-CROSS-TENANT-SECURITY-IMPLEMENTATION-REPORT.md
docs/reports/PHASE-1B-STAGE-4-TASKS-4.3-4.4-IMPLEMENTATION-REPORT.md
docs/reports/PHASE-1B-STAGE-5-1-IMPLEMENTATION-REPORT.md
docs/reports/PHASE-1B-STAGE-5-2-IMPLEMENTATION-REPORT.md
docs/reports/PHASE-1B-STAGE-5-3-IMPLEMENTATION-REPORT.md
docs/reports/PHASE-1B-STAGE-5-3-RBAC-AMENDMENT-REPORT.md
docs/reports/PHASE-1B-STAGE-5-4-IMPLEMENTATION-REPORT.md
docs/reports/PHASE-1B-STAGE-5-5-CLOSURE-REPORT.md
docs/reports/PHASE-1B-STAGE-5-5-PREFLIGHT-REPORT.md
docs/reports/PHASE-1B-STAGE-5-6-IMPLEMENTATION-REPORT.md
docs/reports/PHASE-1B-STAGE-5-7-IMPLEMENTATION-REPORT.md
docs/reports/PHASE-1B-STAGE-5-ARCHITECTURE-REVIEW.md
docs/reports/PHASE-1B-STAGE-6-0-H2-HOST-ISOLATION-REVIEW.md
docs/reports/PHASE-1B-STAGE-6-0-H2-P1-PYTHON-IMAGE-PROVENANCE.md
docs/reports/PHASE-1B-STAGE-6-0-H2-P1-R1-OFFICIAL-IMAGE-PROVENANCE-CLOSURE.md
docs/reports/PHASE-1B-STAGE-6-0-H2-P1-R2-OFFICIAL-SOURCE-BINDING-AND-ATTESTATION-AUDIT.md
docs/reports/PHASE-1B-STAGE-6-0-H2-P1-R3-CURRENT-PYTHON-IMAGE-AUDIT.md
docs/reports/PHASE-1B-STAGE-6-0-H2-P1-R4-ECR-IMAGE-RISK-ACCEPTANCE.md
docs/reports/PHASE-1B-STAGE-6-0-H2-P2-A-LINUX-CP313-WHEEL-AUDIT.md
docs/reports/PHASE-1B-STAGE-6-0-H2-P2-B-LINUX-CP313-WHEEL-ACQUISITION.md
docs/reports/PHASE-1B-STAGE-6-0-H2-P2-C-OFFLINE-INSTALL-VERIFICATION.md
docs/reports/PHASE-1B-STAGE-6-0-H2-P2-C-R1-IMPORT-MAPPING-DIAGNOSTIC.md
docs/reports/PHASE-1B-STAGE-6-0-H2-R1-IMPLEMENTATION-REPORT.md
docs/reports/PHASE-1B-STAGE-6-0-H2-R17-A-ELEVATED-READONLY-EVIDENCE.md
docs/reports/PHASE-1B-STAGE-6-0-H2-R17-B-CONFIGURATION-WIRING-AUDIT.md
docs/reports/PHASE-1B-STAGE-6-0-H2-R17-READINESS-ASSESSMENT.md
docs/reports/PHASE-1B-STAGE-6-0-H2-R18-IDENTITY-ISOLATION-DESIGN.md
docs/reports/PHASE-1B-STAGE-6-0-H2-R19-RUNTIME-IDENTITY-ADR.md
docs/reports/PHASE-1B-STAGE-6-0-H2-R20-MIGRATION-PRIVILEGE-FEASIBILITY.md
docs/reports/PHASE-1B-STAGE-6-0-H2-R21-DISPOSABLE-PG-EXPERIMENT.md
docs/reports/PHASE-1B-STAGE-6-0-H2-R22-MIGRATION-REMEDIATION-DESIGN.md
docs/reports/PHASE-1B-STAGE-6-0-H2-R23-RLS-GUARD-DESIGN-CLOSURE.md
docs/reports/PHASE-1B-STAGE-6-0-H2-R2A-IMPLEMENTATION-REPORT.md
docs/reports/PHASE-1B-STAGE-6-0-H2-R2B-0-ELEVATED-PREFLIGHT-RETRY2.md
docs/reports/PHASE-1B-STAGE-6-0-H2-R2B-0-ELEVATED-PREFLIGHT.md
docs/reports/PHASE-1B-STAGE-6-0-H2-R2B-0-PREFLIGHT.md
docs/reports/PHASE-1B-STAGE-6-0-H2-R2B-1-IDENTITY-PROVISIONING.md
docs/reports/PHASE-1B-STAGE-6-0-H2-R2B-1A-2-API-IDENTITY-REMEDIATION.md
docs/reports/PHASE-1B-STAGE-6-0-H2-R2B-1A-API-IDENTITY-REMEDIATION.md
docs/reports/PHASE-1B-STAGE-6-0-H2-R2B-1B-1-MIGRATION-IDENTITY-REMEDIATION.md
docs/reports/PHASE-1B-STAGE-6-0-H2-R2B-1B-MIGRATION-IDENTITY-PROVISIONING.md
docs/reports/PHASE-1B-STAGE-6-0-H2-R2B-2A-1-CREDENTIAL-ISOLATION-DESIGN-REVISION.md
docs/reports/PHASE-1B-STAGE-6-0-H2-R2B-2A-2-DESIGN-CORRECTION.md
docs/reports/PHASE-1B-STAGE-6-0-H2-R2B-2A-3-REPLACEFILE-DACL-DESIGN-CORRECTION.md
docs/reports/PHASE-1B-STAGE-6-0-H2-R2B-2A-CREDENTIAL-ISOLATION-DESIGN.md
docs/reports/PHASE-1B-STAGE-6-0-H2-R2B-2B-1-CREDENTIAL-ISOLATION-IMPLEMENTATION.md
docs/reports/PHASE-1B-STAGE-6-0-H2-R2B-2B-2-CONFIGURATION-WIRING.md
docs/reports/PHASE-1B-STAGE-6-0-H2-R2B-2B-3-LIVE-IDENTITY-VALIDATION.md
docs/reports/PHASE-1B-STAGE-6-0-H2-R2B-2B-4-LOGON-FAILURE-DIAGNOSTIC.md
docs/reports/PHASE-1B-STAGE-6-0-H2-R2B-2B-5-API-IDENTITY-LIVE-PROBE.md
docs/reports/PHASE-1B-STAGE-6-0-H2-R2B-2B-6-MIGRATION-IDENTITY-LIVE-PROBE.md
docs/reports/PHASE-1B-STAGE-6-0-H2-R2B-2B-6A-DIRECT-PYTHON-LOADER-PROBE.md
docs/reports/PHASE-1B-STAGE-6-0-H2-R2B-2B-6B-MIGRATION-RUNTIME-DESIGN-AUDIT.md
docs/reports/PHASE-1B-STAGE-6-0-H2-R2B-2B-6C-DECISION-2-FINAL-CANDIDATES.md
docs/reports/PHASE-1B-STAGE-6-0-H2-R2B-2B-6C-DECISION-AUDIT.md
docs/reports/PHASE-1B-STAGE-6-0-H2-R2B-2B-6C-INFRA-PREFLIGHT.md
docs/reports/PHASE-1B-STAGE-6-0-H2-R2B-2B-6C-PRE-DEPLOYMENT-PREFLIGHT.md
docs/reports/PHASE-1B-STAGE-6-0-H2-R2B-2B-6C-PY313-PG-VALIDATION-R1.md
docs/reports/PHASE-1B-STAGE-6-0-H2-R2B-2B-6C-PY313-POSTGRES-VALIDATION.md
docs/reports/PHASE-1B-STAGE-6-0-H2-R2B-2B-6C-PY313-PROJECT-MIGRATION.md
docs/reports/PHASE-1B-STAGE-6-0-H2-R2B-2B-6C-PY313-TEST-RUNTIME-PREPARATION-R3.md
docs/reports/PHASE-1B-STAGE-6-0-H2-R2B-2B-6C-PY313-TOPOLOGY-FEASIBILITY-R2.md
docs/reports/PHASE-1B-STAGE-6-0-H2-R3-D-POSTGRES-TEST-CONTRACT-DESIGN.md
docs/reports/PHASE-1B-STAGE-6-0-H2-R3-E-POSTGRES-TEST-HARNESS-FINAL-DESIGN.md
docs/reports/PHASE-1B-STAGE-6-0-H2-R3-F1-POSTGRES-HARNESS-IMPLEMENTATION.md
docs/reports/PHASE-1B-STAGE-6-0-H2-R3-F2-POSTGRESQL-INTEGRATION-VERIFICATION.md
docs/reports/PHASE-1B-STAGE-6-0-H2-R3-F2-TX1-TRANSACTION-FIX.md
docs/reports/PHASE-1B-STAGE-6-0-H2-R3-MIGRATION-RUNTIME-DIAGNOSIS.md
docs/reports/PHASE-1B-STAGE-6-0-H2-R4-A-WINDOWS-RUNTIME-ARTIFACT-AUDIT.md
docs/reports/PHASE-1B-STAGE-6-0-H2-R4-A2-PYTHON314-WINDOWS-FEASIBILITY.md
docs/reports/PHASE-1B-STAGE-6-0-H2-R4-A3-PY31317-SECURITY-EXCEPTION-ASSESSMENT.md
docs/reports/PHASE-1B-STAGE-6-0-H2-R4-B0-DEPLOYMENT-PREFLIGHT.md
docs/reports/PHASE-1B-STAGE-6-0-H2-R4-B0-WHEEL-MANIFEST.csv
docs/reports/PHASE-1B-STAGE-6-0-H2-R4-B1-TRUST-NETWORK-EVIDENCE-CLOSURE.md
docs/reports/PHASE-1B-STAGE-6-0-H2-R4-B2-R2-DEDICATED-VM-FEASIBILITY.md
docs/reports/PHASE-1B-STAGE-6-0-H2-R4-B2-R3-PRIVATE-VSWITCH-ARCHITECTURE.md
docs/reports/PHASE-1B-STAGE-6-0-H2-R4-B2-SECURITY-IMPLEMENTATION-PLAN.md
docs/reports/PHASE-1B-STAGE-6-0-IMPLEMENTATION-REPORT.md
docs/reports/STAGE-6-0-D-0-RUNTIME-CAPABILITY-REVIEW.md
docs/reports/STAGE-6-0-D-1-EXECUTION-MVP.md
docs/reports/STAGE-6-0-D-2-DEEPSEEK-RUNTIME.md
docs/reports/STAGE-6-0-D-2-GIT-CHECKPOINT-INSPECTION.md
docs/reports/STAGE-6-0-D-2-R1-REAL-DEEPSEEK-VERIFICATION.md
docs/reports/STAGE-6-0-D-2-R2-A-CREDENTIAL-PROVISIONING-PREP.md
docs/reports/STAGE-6-0-D-2-R2-B-CREDENTIAL-INJECTION.md
docs/reports/STAGE-6-0-D-2-R2-C-REAL-DEEPSEEK-EXECUTION.md
docs/screenshots/stage6-0a-login.png
docs/screenshots/stage6-0a1-authenticated.png
docs/screenshots/stage6-0a1-login.png
docs/screenshots/stage6-0a1-logout.png
docs/screenshots/stage6-0a2-authenticated.png
docs/screenshots/stage6-0b-authenticated.png
docs/screenshots/stage6-0b1-agents-empty.png
docs/screenshots/stage6-0b1-overview-empty.png
docs/screenshots/stage6-0c1-agent-disabled.png
docs/screenshots/stage6-0c1-agent-list.png
docs/screenshots/stage6-0c2-agent-list.png
docs/screenshots/stage6-0c2-events.png
docs/screenshots/stage6-0d1-execution.png
docs/screenshots/stage6-0d1-runs-page.png
docs/screenshots/stage6-0d2-deepseek-failed-no-key.png
docs/screenshots/stage6-0d2-r2c-real-deepseek.png
openspec/changes/phase-1-b-identity-tenancy-registry/evidence/stage-5/stage5-6-api.log.err
openspec/changes/phase-1-b-identity-tenancy-registry/evidence/stage-5/stage5-7-api.log.err
openspec/changes/phase-1-b-identity-tenancy-registry/evidence/stage-6/stage6-0-host-api.log.err
scripts/examples/agent-registry-api.ps1
scripts/lib/api-environment.ps1
scripts/lib/run-api-allowlisted.ps1
scripts/provision-dev-identity.ps1
scripts/provision-stage5-7-dev-tenant.ps1
scripts/verify-stage4-context.ps1
scripts/verify-stage4-context.py
scripts/verify-stage4-cross-tenant.ps1
scripts/verify-stage4-cross-tenant.py
scripts/verify-stage4-rls.ps1
scripts/verify-stage4-runtime-role.ps1
scripts/verify-stage4-runtime-role.py
scripts/verify-stage5-1-schema.ps1
scripts/verify-stage5-1-schema.py
scripts/verify-stage5-2-rls.ps1
scripts/verify-stage5-2-rls.py
scripts/verify-stage5-3.ps1
scripts/verify-stage5-3.py
scripts/verify-stage5-4-api.ps1
scripts/verify-stage5-4-api.py
scripts/verify-stage5-6.ps1
scripts/verify-stage5-6.py
scripts/verify-stage5-7.ps1
scripts/verify-stage5-7.py
scripts/verify-stage6-0.ps1
scripts/verify-stage6-0.py
```

## Appendix C — `git diff --stat`

```text
 .env.example                                       |  13 +-
 .github/workflows/ci.yml                           |   4 +-
 README.md                                          |  97 ++-
 apps/console/playwright.config.ts                  |   3 +-
 apps/console/src/App.tsx                           |  53 +-
 apps/console/src/components/layout/app-shell.tsx   |   2 +-
 apps/console/src/components/layout/sidebar.tsx     |   2 +-
 apps/console/src/components/layout/topbar.tsx      |  63 +-
 .../src/features/agents/agent-filters.test.ts      |  32 +-
 apps/console/src/features/agents/agent-filters.ts  |  18 +-
 apps/console/src/features/agents/presentation.ts   |  21 +-
 apps/console/src/lib/api-client.test.ts            | 301 ++++++++-
 apps/console/src/lib/queries.ts                    | 274 +++++++-
 apps/console/src/main.tsx                          |   6 +-
 apps/console/src/pages/agent-detail-page.tsx       | 686 +++++++++++++++++----
 apps/console/src/pages/agents-page.test.tsx        | 172 +++++-
 apps/console/src/pages/agents-page.tsx             | 122 ++--
 apps/console/src/pages/overview-page.tsx           |  67 +-
 apps/console/src/pages/runs-traces-page.tsx        | 254 +++++++-
 apps/console/src/pages/settings-page.tsx           |   9 +-
 apps/console/src/test/fixtures.ts                  |  70 +--
 apps/console/src/test/render.tsx                   |  24 +-
 apps/console/src/vite-env.d.ts                     |   4 +
 backend/.python-version                            |   2 +-
 backend/README.md                                  |  38 +-
 backend/app/api/deps.py                            |  60 +-
 backend/app/api/router.py                          |   3 +-
 backend/app/api/routes/agents.py                   | 479 ++++++++++++--
 backend/app/api/routes/me.py                       |  27 +-
 backend/app/core/config.py                         | 355 ++++++++++-
 backend/app/core/database.py                       |   4 +-
 backend/app/core/middleware.py                     |  13 +-
 backend/app/core/security.py                       |  12 +-
 backend/app/core/tenancy.py                        |  34 +-
 backend/app/domain/models.py                       | 403 +++++++++++-
 backend/app/main.py                                |  76 ++-
 backend/app/schemas/agents.py                      | 180 ++++--
 backend/app/schemas/me.py                          |  19 +
 backend/app/services/agents.py                     |  70 ---
 backend/app/services/health.py                     |   4 +-
 backend/migrations/env.py                          |  85 ++-
 backend/pyproject.toml                             |   4 +-
 backend/tests/conftest.py                          | 117 +++-
 backend/tests/test_agents.py                       |  58 --
 backend/tests/test_config.py                       | 127 +++-
 backend/tests/test_errors.py                       |  11 +-
 backend/tests/test_health.py                       |   9 +-
 backend/tests/test_me.py                           |  35 +-
 backend/tests/test_tenancy.py                      |  26 +-
 backend/uv.lock                                    | 251 ++++----
 docker-compose.yml                                 |  31 +-
 docs/ADR/0003-api-contract-and-health.md           |   4 +
 docs/ADR/0008-tenant-isolation-and-rls.md          | 142 ++---
 docs/ADR/0009-persistent-agent-registry.md         | 140 +++--
 docs/ARCHITECTURE.md                               | 242 ++++++--
 docs/DEVELOPMENT.md                                | 159 ++++-
 docs/VERIFICATION.md                               |   2 +-
 .../phase-1-b-identity-tenancy-registry/design.md  |  92 +--
 .../proposal.md                                    |   4 +-
 .../specs/agent-registry/spec.md                   |  33 +-
 .../specs/identity-authentication/spec.md          |  10 +-
 .../specs/tenant-isolation/spec.md                 |  26 +-
 .../phase-1-b-identity-tenancy-registry/tasks.md   | 147 +++--
 openspec/specs/phase-1-a-foundation/spec.md        |   2 +-
 packages/api-client/src/client.ts                  | 237 ++++++-
 packages/api-client/src/index.ts                   |  23 +-
 packages/api-client/src/schemas.ts                 | 154 +++--
 scripts/bootstrap.ps1                              |   2 +-
 scripts/dev-api.ps1                                |  16 +-
 scripts/e2e.ps1                                    |   8 -
 70 files changed, 4902 insertions(+), 1371 deletions(-)
```

## Appendix D — Staged diff stat

```text
NONE
```

## Report Artifact

This inspection report was created after the status/untracked measurements above; it is itself one additional untracked file. No source, config, database, or Git state was modified.
