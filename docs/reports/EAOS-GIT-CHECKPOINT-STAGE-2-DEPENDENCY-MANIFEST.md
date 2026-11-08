# EAOS Git Checkpoint — Stage 2 Dependency Manifest

- **Repository:** `E:\openSpec\enterprise-agent-os`
- **Baseline HEAD:** `855028cd12918d5f3fea4ec1bd6681686814e917`
- **Mode:** read-only dependency analysis
- **Git writes:** NONE
- **Source/config/database changes:** NONE
- **Only artifact:** this report

Labels: **FACT**, **INFERENCE**, **UNKNOWN**.

## Required Results

```text
PREREQUISITE_FILES_COUNT = UNKNOWN
D1_FILES_COUNT = 30
D2_FILES_COUNT = 28
MIXED_FILES_COUNT = 25
UNRELATED_FILES_COUNT = UNKNOWN

MANIFEST_A_COMPLETE = NO
MANIFEST_B_COMPLETE = NO
MANIFEST_C_COMPLETE = NO

DEPENDENCY_ORDER_VALID = YES
SENSITIVE_CONTENT_FOUND = NO
READY_FOR_SELECTIVE_STAGING = NO
```

`PREREQUISITE_FILES_COUNT` and `UNRELATED_FILES_COUNT` are `UNKNOWN` because the repository does not
record per-hunk stage provenance and there is no committed C.2 baseline from which to classify every
remaining file. A known-minimum prerequisite list is provided, but it is explicitly not a complete
file-level manifest.

## 1. Why File-Level Manifests Cannot Be Complete

**FACT:** D1 and D2 changes coexist in the same uncommitted files. Examples:

- `backend/app/domain/models.py` contains C.2 Agent models, D1 `ExecutionRun`, and D2 DeepSeek metadata
  columns.
- `backend/app/services/execution_service.py` contains D1 run persistence plus D2 runtime/provider
  metadata.
- `apps/console/src/pages/agent-detail-page.tsx` contains C.2 Agent editing/lifecycle, D1 Execute/Runs,
  and D2 runtime display/natural-language execution.
- `packages/api-client/src/schemas.ts` contains C.2 schemas, D1 ExecutionRun schemas, and D2
  provider/usage fields.

A file-level `git add` cannot separate those changes. The CTO rule says mixed files must not be placed
directly in any manifest; therefore Manifests A, B, and C cannot be complete at file level.

**INFERENCE:** a clean staged history requires hunk-level staging (`git add -p`/equivalent), or a
combined D1+D2 checkpoint, or a deliberate rewrite of a temporary staging branch. This stage performs
none of those operations.

## 2. Dependency Chain

**FACT:** logical dependency order:

```text
Prerequisite baseline (C.2 and earlier)
  -> D.1 deterministic execution
  -> D.2 DeepSeek runtime
```

Migration chain is valid and ordered:

```text
0007_agent_rls_grants
  -> 0008_execution_runs
  -> 0009_exec_ts_grants
  -> 0010_exec_run_insert_grant
  -> 0011_deepseek_runtime_metadata
```

Actual revision/down_revision checks:

```text
0008_execution_runs          down_revision=0007_agent_rls_grants
0009_exec_ts_grants          down_revision=0008_execution_runs
0010_exec_run_insert_grant   down_revision=0009_exec_ts_grants
0011_deepseek_runtime_metadata down_revision=0010_exec_run_insert_grant
```

**FACT:** D2 cannot run without D1's execution API, Run persistence, runtime abstraction, RBAC, and
migrations. D1 cannot run without the C.2 Agent/auth/tenant baseline.

**INFERENCE:** the logical dependency order is valid, but file-level selective staging is not.

## 3. Manifest A — Known Prerequisite Baseline

This is a **known-minimum candidate subset**, not a complete manifest. The complete prerequisite set
would include all required C.2/auth/tenant/agent changes, and several of those files are mixed with
D1/D2 changes and cannot be selected directly.

### Backend runtime prerequisites — known candidates

```text
backend/app/main.py
backend/app/api/deps.py
backend/app/api/routes/agents.py
backend/app/api/routes/me.py
backend/app/core/security.py
backend/app/core/tenancy.py
backend/app/core/database.py
backend/app/core/middleware.py
backend/app/schemas/agents.py
backend/app/schemas/me.py
backend/app/services/agent_service.py
backend/app/repositories/agent_repository.py
```

### C.2 migrations

```text
backend/migrations/versions/20261105_0001_initial_tenancy.py
backend/migrations/versions/20261105_0002_oidc_identity_columns.py
backend/migrations/versions/20261105_0003_oidc_pair_constraint.py
backend/migrations/versions/20261105_0004_membership_lifecycle_rbac.py
backend/migrations/versions/20261105_0005_tenant_rls_grants.py
backend/migrations/versions/20261105_0006_agent_registry.py
backend/migrations/versions/20261105_0007_agent_rls_grants.py
```

### Console prerequisites — known candidates

```text
apps/console/src/App.tsx
apps/console/src/main.tsx
apps/console/src/auth/auth-gate.tsx
apps/console/src/auth/auth-session.tsx
apps/console/src/tenants/tenant-context.tsx
apps/console/src/components/layout/app-shell.tsx
apps/console/src/components/layout/topbar.tsx
apps/console/src/pages/agents-page.tsx
apps/console/src/pages/overview-page.tsx
apps/console/src/lib/auth-fetch.ts
```

### Mixed prerequisite blockers

The following prerequisites also contain D1 and/or D2 modifications and cannot be placed in A as-is:

```text
backend/app/domain/models.py
backend/app/api/router.py
backend/app/core/rbac.py
apps/console/src/lib/queries.ts
packages/api-client/src/client.ts
packages/api-client/src/index.ts
packages/api-client/src/schemas.ts
apps/console/src/pages/agent-detail-page.tsx
```

**FACT:** `MANIFEST_A_COMPLETE = NO`.

**FACT:** `PREREQUISITE_FILES_COUNT = UNKNOWN`; no reliable stage metadata exists for the remaining
C.2/earlier changes.

## 4. Manifest B — D.1 Deterministic Execution

D1 file set: **30 files** (27 D1 source files from the D1 report, plus D1 report + 2 screenshots; the
D1 source list includes 3 migrations and 2 pagination helpers).

### B-clean candidates — 10

These appear D1-only relative to the evidence available:

```text
backend/app/domain/pagination.py
backend/app/api/pagination.py
backend/app/repositories/execution_run_repository.py
backend/app/runtime/__init__.py
backend/migrations/versions/20261108_0008_execution_runs.py
backend/migrations/versions/20261108_0009_exec_ts_grants.py
backend/migrations/versions/20261108_0010_exec_run_insert_grant.py
docs/reports/STAGE-6-0-D-1-EXECUTION-MVP.md
docs/screenshots/stage6-0d1-execution.png
docs/screenshots/stage6-0d1-runs-page.png
```

### B-mixed blockers — 20

```text
backend/app/domain/models.py                  A+B+C
backend/app/api/router.py                     A+B
backend/app/api/routes/execution.py           B+C
backend/app/core/rbac.py                      A+B
backend/app/runtime/base.py                   B+C
backend/app/runtime/deterministic.py          B+C
backend/app/schemas/execution_runs.py         B+C
backend/app/services/execution_service.py     B+C
backend/tests/test_execution_runtime.py       B+C
backend/tests/test_rbac.py                    A+B
backend/tests/test_tenancy.py                 A+B
backend/tests/test_agent_api.py               A+B
packages/api-client/src/schemas.ts            A+B+C
packages/api-client/src/index.ts              A+B
packages/api-client/src/client.ts             A+B
apps/console/src/lib/queries.ts               A+B
apps/console/src/pages/agent-detail-page.tsx  A+B+C
apps/console/src/pages/runs-traces-page.tsx   B+C
apps/console/src/lib/api-client.test.ts       A+B+C
apps/console/src/pages/agents-page.test.tsx   A+B+C
```

**FACT:** `MANIFEST_B_COMPLETE = NO`; 20 of 30 D1 files are mixed.

## 5. Manifest C — D.2 DeepSeek Runtime

D2 file set: **28 files**, including 5 reports and 2 screenshots.

### C-clean candidates — 11

```text
backend/app/runtime/deepseek.py
backend/app/runtime/factory.py
backend/migrations/versions/20261108_0011_deepseek_runtime_metadata.py
backend/tests/test_deepseek_runtime.py
docs/reports/STAGE-6-0-D-2-DEEPSEEK-RUNTIME.md
docs/reports/STAGE-6-0-D-2-R1-REAL-DEEPSEEK-VERIFICATION.md
docs/reports/STAGE-6-0-D-2-R2-A-CREDENTIAL-PROVISIONING-PREP.md
docs/reports/STAGE-6-0-D-2-R2-B-CREDENTIAL-INJECTION.md
docs/reports/STAGE-6-0-D-2-R2-C-REAL-DEEPSEEK-EXECUTION.md
docs/screenshots/stage6-0d2-deepseek-failed-no-key.png
docs/screenshots/stage6-0d2-r2c-real-deepseek.png
```

### C-mixed blockers — 17

```text
backend/app/core/config.py                     A+C
backend/app/domain/agent_config.py             A+C
backend/app/domain/models.py                   A+B+C
backend/app/runtime/base.py                    B+C
backend/app/runtime/deterministic.py           B+C
backend/app/services/execution_service.py      B+C
backend/app/schemas/execution_runs.py          B+C
backend/app/api/routes/execution.py            B+C
backend/tests/test_agent_config.py             A+C
backend/tests/test_execution_runtime.py        B+C
.env.example                                   A+C
scripts/lib/api-environment.ps1                A+C
packages/api-client/src/schemas.ts             A+B+C
apps/console/src/pages/agent-detail-page.tsx   A+B+C
apps/console/src/pages/runs-traces-page.tsx    B+C
apps/console/src/lib/api-client.test.ts        A+B+C
apps/console/src/pages/agents-page.test.tsx    A+B+C
```

**FACT:** `MANIFEST_C_COMPLETE = NO`; 17 of 28 D2 files are mixed.

## 6. Mixed-File Summary

Known mixed count in the D1/D2 union: **25**.

Breakdown:

```text
D1-only mixed: 8
D2-only mixed: 5
D1+D2 mixed:  12
Total:        25
```

`backend/app/domain/models.py`, `packages/api-client/src/schemas.ts`,
`apps/console/src/pages/agent-detail-page.tsx`, `apps/console/src/lib/api-client.test.ts`, and
`apps/console/src/pages/agents-page.test.tsx` are the clearest A+B+C mixed files.

## 7. Unrelated or Unclassified Files

**FACT:** 272 non-D2 files exist, consisting of 62 tracked dirty files and 210 untracked files.

**UNKNOWN:** exact split between prerequisite A and unrelated files is not provable from the worktree
alone. The earlier inspection found many C.2/earlier code, documentation, screenshots, and scripts.
Therefore:

```text
UNRELATED_FILES_COUNT = UNKNOWN
```

No file was deleted or moved.

## 8. Migration, Tests, Reports, Sensitive Content

### Migrations

Sequence is valid (Section 2). D1 and D2 migrations are present.

### Tests

D1 tests are present but mixed with prerequisite/D2 changes:

```text
backend/tests/test_execution_runtime.py
backend/tests/test_rbac.py
backend/tests/test_tenancy.py
backend/tests/test_agent_api.py
```

D2 tests:

```text
backend/tests/test_agent_config.py
backend/tests/test_deepseek_runtime.py
```

`test_agent_config.py` is A+C mixed; `test_deepseek_runtime.py` is C-clean.

### Reports and screenshots

All D1 reports/screenshots and all D2 reports/screenshots exist.

**FACT:** all are untracked; none is in Git.

### Sensitive content

**FACT:** the prior inspection found no real API key, bearer token, private key, or certificate in the
pending paths.

- `.env` exists but is ignored and not tracked.
- The protected `api.env` is outside the repository.
- `.env.example` contains empty placeholders.
- The content-scan hits were empty placeholders, test code variables, and a quoted script fragment,
  not credentials.

```text
SENSITIVE_CONTENT_FOUND = NO
```

## 9. Independent Commit Check

**FACT:** logical order A -> B -> C and migration order 0007 -> 0008 -> 0009 -> 0010 -> 0011 are valid.

**FACT:** file-level selective staging cannot produce three complete independent commits because:

- D1 mixed with prerequisite: 8 known files.
- D2 mixed with prerequisite: 5 known files.
- D1 and D2 mixed together: 12 known files.
- 25 mixed files total.

Recommended options for CTO:

1. Approve a combined D1+D2 checkpoint (with a prerequisite baseline separately staged).
2. Authorize hunk-level staging for the mixed files and split the commits deliberately.
3. Create a temporary integration branch/checkpoint and document it as one combined feature commit.

None of these was executed.

## 10. Final Status

```text
MANIFEST_A_COMPLETE = NO
MANIFEST_B_COMPLETE = NO
MANIFEST_C_COMPLETE = NO
DEPENDENCY_ORDER_VALID = YES (logical and migration order)
SENSITIVE_CONTENT_FOUND = NO
READY_FOR_SELECTIVE_STAGING = NO
```

No `git add`, `git commit`, `git reset`, `git clean`, `git stash`, or `git checkout` was executed.
No source, migration, database, API configuration, or existing work was modified.
