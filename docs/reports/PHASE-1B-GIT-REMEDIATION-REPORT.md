# Phase 1-B Git Remediation Report

- **Project:** `E:\openSpec\enterprise-agent-os`
- **Date:** 2026-11-05
- **Mode:** Authorized local history remediation and Stage 2 revalidation
- **Remote push:** not performed
- **Stage 3 code:** not implemented

## 1. Commit History

| Item                          | Value                                                          |
| ----------------------------- | -------------------------------------------------------------- |
| Original commit               | `a2fda92082af02735e9cc5322b27cdbb0c029cfc`                     |
| Original parent               | `060755cb8a46eef74f54ca3a494acf915a7d0254`                     |
| Rewritten intermediate commit | `01328241cab2a3d4fac61b4ab82c392c13af94e2`                     |
| New clean checkpoint commit   | `54aebc5220a5fe672848e254b460c2f28524df08`                     |
| Branch                        | `master`                                                       |
| New commit message            | `Enterprise Agent OS — Phase 1-B Stage 2 Clean Git Checkpoint` |

The final report is committed immediately after the checkpoint so the report can contain the checkpoint
SHA without a self-referential commit. No amend, reset, revert, or force-push was used.

## 2. External Backup and Bundle

External controlled root:

```text
E:\openSpec\secure-backups\enterprise-agent-os\phase-1b-stage2
```

ACL is restricted to the current account and SYSTEM.

### Database backups

| File                                                |   Size | SHA-256                                                            | External path                                                        |
| --------------------------------------------------- | -----: | ------------------------------------------------------------------ | -------------------------------------------------------------------- |
| `enterprise_agent_os_20261105T192735.dump`          |  8,962 | `B506DF83C4C3D57D0C7C07EC743BF8ADEF33BC07AAD561ACFCE0707654686787` | `database-backups/enterprise_agent_os_20261105T192735.dump`          |
| `enterprise_agent_os_pre_0003_20261105T202335.dump` | 10,585 | `B6C32B2436046907ADC5C3D523FC49BBF720908A4ED8866768DDEFBC11A181FA` | `database-backups/enterprise_agent_os_pre_0003_20261105T202335.dump` |

Copy hashes matched originals. The original repository copies were removed from the worktree by the
history rewrite; the external copies remain.

### Git bundle

| Item             | Value                                                                                                              |
| ---------------- | ------------------------------------------------------------------------------------------------------------------ |
| Path             | `E:\openSpec\secure-backups\enterprise-agent-os\phase-1b-stage2\git-bundle\repo-before-remediation-a2fda92.bundle` |
| Size             | 935,084 bytes                                                                                                      |
| SHA-256          | `63581B10854B7C86D65E23EDC9581661FCA9DD54DF75CEDE45DFEB11DD4850F4`                                                 |
| Verify           | PASS; contains `refs/heads/master` and `HEAD` at `a2fda92`                                                         |
| Complete history | yes                                                                                                                |

The bundle contains the old dumps and is therefore itself a sensitive database backup. It must remain
in controlled external storage and must not be pushed to GitHub or shared storage.

## 3. git-filter-repo

- Package: `git-filter-repo 2.47.0`
- Installed with Python 3.12 user-site pip; project `pyproject.toml`, `uv.lock`, and runtime
  dependencies were not modified.
- Exact paths removed:
  - `.../evidence/stage-2/backup/enterprise_agent_os_20261105T192735.dump`
  - `.../evidence/stage-2-closure/backup/enterprise_agent_os_pre_0003_20261105T202335.dump`
- Command used `--invert-paths` with only those two `--path` values.

After rewrite and cleanup:

- `git log --all --name-status` has no `.dump` path;
- `git rev-list --objects --all` has no dump entries;
- old blobs `d8f0b786...` and `e1fb2996...` are not valid objects;
- old commit `a2fda92` is not a valid object in the local repository;
- `git fsck --full` passes.

## 4. Reflog and GC

The rewritten repository was verified against the external bundle before cleanup.

- `git reflog expire --expire=now --all`: executed;
- `git gc --prune=now`: executed;
- current refs: only `refs/heads/master`;
- no tags, remotes, stashes, or extra worktrees.

## 5. Ignore and Whitespace

`.gitignore` now contains:

```gitignore
# Database backups — never commit
*.dump
**/backup/
```

Verified with `git check-ignore`: both test paths are ignored.

Whitespace was removed only from:

- `evidence/stage-1/consistency-check.txt`
- `evidence/stage-1/keycloak-image.txt`

`git diff HEAD^ HEAD --check` passes on the checkpoint commit (exit 0). A follow-up report-only commit
is checked separately.

## 6. Secret Scan

- No `.env` or `.env.stage2-clean` in Git history.
- No known `.env` secret values in tracked files or evidence logs.
- No Token/API-key/private-key pattern hits.
- No `.dump` in current history after rewrite.
- No real user rows in the dumps; no password hashes or credentials found.
- No `.log` files were force-added; 127 logs are in controlled external storage.

## 7. Evidence Manifest

`docs/reports/PHASE-1B-EVIDENCE-MANIFEST.md` records 138 evidence files:

- 11 versioned `.txt` evidence files;
- 127 externally stored `.log` files;
- each entry has path, type, producing stage, purpose, SHA-256, security review, storage, and review
  status.

All 113 earlier logs and 14 new remediation logs were copied to:

```text
E:\openSpec\secure-backups\enterprise-agent-os\phase-1b-stage2\evidence-logs
```

Copy hashes matched. No failed or missing referenced log was fabricated.

## 8. Stage 1/2 Regression

### Backend

| Check                           | Result                            |
| ------------------------------- | --------------------------------- |
| Ruff lint                       | PASS                              |
| Ruff format                     | PASS                              |
| pytest                          | 22 passed                         |
| Alembic head                    | `0003_oidc_pair_constraint`       |
| OIDC pair constraint            | PASS, all positive/negative cases |
| Real DB privilege suite         | PASS                              |
| `eaos_app` login                | PASS                              |
| `eaos_app` negative permissions | PASS                              |
| API runtime identity            | `eaos_app/eaos_app`               |
| API liveness / readiness        | 200 / 200                         |
| DB stopped readiness            | 503                               |
| DB restored readiness           | 200                               |
| API auto-Alembic                | absent; `alembic current` denied  |
| API logger                      | “migrations are disabled here”    |

### Frontend

| Check                      | Result                                        |
| -------------------------- | --------------------------------------------- |
| Prettier                   | PASS                                          |
| ESLint                     | PASS                                          |
| TypeScript                 | PASS                                          |
| Vitest                     | 16 passed                                     |
| Production build           | PASS                                          |
| Playwright behavior        | 5 passed                                      |
| Playwright screenshot spec | NOT RUN (would overwrite tracked screenshots) |

Playwright used system Chrome because the Playwright browser CDN download stalled. The behavior suite
was executed against the running app-role API.

### Infrastructure

| Check                                          | Result           |
| ---------------------------------------------- | ---------------- |
| Compose base/test/clean config                 | PASS             |
| API image build                                | PASS             |
| PostgreSQL                                     | 16.15            |
| Redis                                          | 7.4.12           |
| OPA                                            | 1.22.0           |
| Keycloak                                       | 26.8.1           |
| Clean project start on retained volumes        | PASS             |
| Clean API readiness / app role                 | 200 / `eaos_app` |
| Clean Keycloak realm/client/direct-token tests | PASS             |
| Existing clean volume rechecked, not recreated | yes              |

No fresh clean volume was created during revalidation, to preserve the retained test volume. The fresh
bootstrap evidence from the closure stage remains in the external manifest; the existing clean project
was started, migrated-state checked, API-checked, and Keycloak-tested.

## 9. Database Security

- head `0003_oidc_pair_constraint`;
- `ck_users_oidc_identity_pair` present;
- `eaos_app`: non-superuser, no BYPASSRLS, no inherit, no `eaos` membership;
- users table-level SELECT: false;
- allowed users columns: `id`, `oidc_issuer`, `oidc_subject`, `is_active`;
- email/display_name denied;
- tenant/membership access denied;
- DDL, writes, TRUNCATE, `SET ROLE eaos` denied;
- users/tenants/memberships: `0/0/0`;
- no permission expansion performed.

## 10. Volumes

Retained:

- `enterprise-agent-os_postgres-data`
- `enterprise-agent-os_redis-data`
- `enterprise-agent-os_keycloak-db-data`
- `eaos-stage2-clean_postgres-data`
- `eaos-stage2-clean_redis-data`
- `eaos-stage2-clean_keycloak-db-data`

All dev and clean containers were stopped after revalidation. No volume was deleted, recreated, or
cleared.

## 11. Unexecuted Items and Risks

- Playwright screenshot spec: NOT RUN to avoid overwriting tracked screenshots.
- Fresh clean-volume creation: NOT RUN; existing retained clean volumes were revalidated instead.
- Remote push: NOT PERFORMED.
- External bundle and dumps remain sensitive; access must remain controlled.
- System Chrome was used for Playwright; this is a browser-runtime difference from bundled Chromium.

## 12. Final Summary

```text
GIT REMEDIATION: PASS
HISTORY CLEANUP: PASS
SECRET SCAN: PASS
BUNDLE VERIFICATION: PASS
EXTERNAL BACKUP: PASS
PHASE 1-A FREEZE: PASS
STAGE 1/2 CONTENT: PASS
DATABASE SECURITY: PASS
BACKEND REGRESSION: PASS
FRONTEND REGRESSION: PASS
INFRASTRUCTURE REGRESSION: PASS
OPENSPEC VALIDATION: PASS
WHITESPACE CHECK: PASS
GIT FSCK: PASS
WORKTREE: CLEAN (after this report commit)
NEW COMMIT SHA: 54aebc5220a5fe672848e254b460c2f28524df08
REMOTE PUSH: NOT PERFORMED
STAGE 3: READY
```
