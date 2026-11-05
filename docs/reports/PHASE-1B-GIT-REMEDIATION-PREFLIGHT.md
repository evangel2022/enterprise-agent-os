# Phase 1-B Git History Remediation — Preflight Report

- **Project:** `E:\openSpec\enterprise-agent-os`
- **Mode:** Read-only preflight only
- **Date:** 2026-11-05
- **Status:** **PREFLIGHT COMPLETE — REMEDIATION NOT EXECUTED — AWAITING PROJECT-OWNER APPROVAL**
- **Original commit:** `a2fda92082af02735e9cc5322b27cdbb0c029cfc`
- **History rewrite:** not performed
- **New checkpoint commit:** not created
- **Remote push:** not performed
- **Stage 3:** not started

## 1. Git State

| Item                            | Value                                             |
| ------------------------------- | ------------------------------------------------- |
| Branch                          | `master` only                                     |
| HEAD                            | `a2fda92082af02735e9cc5322b27cdbb0c029cfc`        |
| Parent                          | `060755cb8a46eef74f54ca3a494acf915a7d0254`        |
| Commit subject                  | `Enterprise Agent OS — Phase 1-B Stage 2 Closure` |
| Commit time                     | 2026-11-05 20:44:49 +0800                         |
| Commit author                   | `evangel2022 <evangel2022@163.com>`               |
| Commit files                    | 63 (37 added, 26 modified, 0 deleted)             |
| Other branches                  | none                                              |
| Tags                            | none                                              |
| Remote refs                     | none (`git remote -v` empty)                      |
| Worktrees                       | only `E:/openSpec/enterprise-agent-os`            |
| Stashes                         | none                                              |
| Unmerged branches               | none                                              |
| Reflog                          | HEAD/master at `a2fda92`; prior at `060755c`      |
| Refs containing original commit | only `refs/heads/master`                          |

No other Git refs depend on the original commit. The reflog independently retains the old commit and
must be considered in cleanup.

## 2. Sensitive Backup Inventory

Both tracked backups are PostgreSQL custom-format dumps:

| Path                                                                                                                                     |         Size | SHA-256                                                            | Git blob                                   |
| ---------------------------------------------------------------------------------------------------------------------------------------- | -----------: | ------------------------------------------------------------------ | ------------------------------------------ |
| `openspec/changes/phase-1-b-identity-tenancy-registry/evidence/stage-2/backup/enterprise_agent_os_20261105T192735.dump`                  |  8,962 bytes | `B506DF83C4C3D57D0C7C07EC743BF8ADEF33BC07AAD561ACFCE0707654686787` | `d8f0b7863586cbc34e7fa4ec1e4e1126d8490c9e` |
| `openspec/changes/phase-1-b-identity-tenancy-registry/evidence/stage-2-closure/backup/enterprise_agent_os_pre_0003_20261105T202335.dump` | 10,585 bytes | `B6C32B2436046907ADC5C3D523FC49BBF720908A4ED8866768DDEFBC11A181FA` | `e1fb2996b14df33c5194f62bac62d76536a84216` |

Both paths appear only in commit `a2fda92`; no earlier occurrence was found. The parent `060755c` does
not contain either path.

Dump data inspection:

- all four data tables have empty `COPY` blocks;
- `users`, `tenants`, and `tenant_memberships` contain no data rows;
- no password hashes, tokens, private keys, or real user rows were found;
- the dumps still contain schema/ACL information and are database backups, so they are not acceptable
  in a clean Git history.

No other tracked `.dump`, `.bak`, `.snapshot`, `.tar`, `.tgz`, `.gz`, `.zip`, or `.7z` files were found.
The only tracked `.sql` file is `infrastructure/postgres/roles/eaos_app.sql`, an intentionally
versioned role script with no password literal; it is not a database backup.

## 3. Worktree and Uncommitted Files

Before this report:

- `git diff` empty;
- `git diff --cached` empty;
- untracked: `docs/reports/PHASE-1B-POST-COMMIT-SECURITY-AUDIT.md` (prior audit report).

After this report, the only additional untracked path is:

```text
docs/reports/PHASE-1B-GIT-REMEDIATION-PREFLIGHT.md
```

No stage or code changes were made.

## 4. Tool Availability

`git filter-repo` is **not installed**:

```text
git: 'filter-repo' is not a git command.
python: No module named git_filter_repo
```

It was not installed, and no alternative history-rewrite command was run. Installation/approval is an
execution prerequisite.

## 5. External Backup Location

The proposed controlled location:

```text
E:\openSpec\secure-backups\enterprise-agent-os\phase-1b-stage2
```

is currently **absent**. Parent directories `E:\openSpec\secure-backups` and `E:\openSpec\backups` are
also absent. No files were copied or moved.

The project owner must confirm/create the external controlled location before remediation. A repository
bundle should also be stored there before any rewrite.

## 6. Proposed Remediation Sequence (NOT EXECUTED)

After approval and after `git filter-repo` availability is arranged:

1. Stop all writers; do not delete volumes.
2. Copy both dump files to the approved external path and verify size/SHA-256.
3. Create an external Git bundle:
   ```powershell
   git bundle create <external-path>\repo-before-remediation-a2fda92.bundle --all
   ```
4. Rewrite history to remove exactly the two paths:
   ```powershell
   git filter-repo --force --invert-paths `
     --path "openspec/changes/phase-1-b-identity-tenancy-registry/evidence/stage-2/backup/enterprise_agent_os_20261105T192735.dump" `
     --path "openspec/changes/phase-1-b-identity-tenancy-registry/evidence/stage-2-closure/backup/enterprise_agent_os_pre_0003_20261105T202335.dump"
   ```
5. Expire old local reflogs and prune unreachable objects only after confirming the external bundle:
   ```powershell
   git reflog expire --expire=now --all
   git gc --prune=now
   ```
6. Add ignore protection:
   ```text
   *.dump
   **/backup/
   ```
   Keep explicit `.txt` metadata if desired; do not ignore reviewed evidence wholesale.
7. Remove trailing whitespace in:
   - `evidence/stage-1/consistency-check.txt`
   - `evidence/stage-1/keycloak-image.txt`
8. Create an evidence manifest containing path, purpose, SHA-256, producing stage, and review status.
   Do not force-add `.log` files without a separate review.
9. Re-run all Stage 1/2 regression, database/API checks, OpenSpec strict validation, report-link checks,
   and secret scans.
10. Create a new checkpoint commit and record its SHA.

## 7. Revalidation Requirements After Rewrite

- `git log --all --name-status` contains neither `.dump` path.
- `git rev-list --objects --all` contains no dump blob `d8f0b786...` or `e1fb2996...`.
- `git fsck --full` passes.
- only the intended `master`/new refs exist; no tags/remotes were created.
- `git reflog` no longer points to `a2fda92` or its dump-containing objects.
- `.gitignore` prevents future `*.dump` and backup directories.
- `git diff HEAD^ HEAD --check` exits 0.
- Phase 1-A frozen files remain unchanged.
- Stage 1/2 functional files/migrations remain complete.
- Database head remains `0003_oidc_pair_constraint`; `eaos_app` remains minimal; API stays `eaos_app`
  and never auto-migrates.
- Original dev/clean volumes remain present.
- All test/audit evidence is recorded, without secrets.

## 8. Blocking Decisions

1. Approve the history rewrite and the exact two paths.
2. Approve installing or otherwise providing `git filter-repo`.
3. Confirm/create the external controlled backup path.
4. Decide whether any `.log` evidence should be explicitly committed or kept in an external evidence
   store.
5. Confirm that no remote push will occur.

**No history cleanup or new checkpoint is authorized by this preflight report alone.** No Stage 3 work
has started.
