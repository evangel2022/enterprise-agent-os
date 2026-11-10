# Proposal — Phase E.4-2B Agent Lifecycle Console Polish

**Change ID:** `phase-e-4-2b-agent-lifecycle-console-polish`

## Why

E.4-2A found that Agent lifecycle functionality is implemented, but the Console still describes it as
read-only/deferred. It also exposes unauthorized lifecycle controls and filters only already-loaded
Registry records instead of using the API's server-side filters.

## What Changes

- Align Registry, Detail, Availability, Record Identity, and empty/footer copy with the implemented
  lifecycle, runtime, and execution capabilities.
- Keep deferred governance capabilities deferred.
- Project the authenticated tenant role to the existing backend permission model for action visibility.
- Hide unauthorized lifecycle/execution controls and require `audit:read` for lifecycle evidence.
- Display Created By, Updated By, and conditional Archived By; label actor UUIDs explicitly.
- Rename Agent Events product copy to Lifecycle Evidence and state that it is not compliance audit.
- Use server-side status, risk, and Agent type filters with tenant/filter-aware cursor keys.
- Preserve existing tests and add focused permission, evidence, filter, and copy coverage.

## Non-Goals

- No backend, RBAC, RLS, data model, migration, approval, compliance audit, directory, or provider changes.
- No automatic demo Agent creation.
- No paid model calls.
