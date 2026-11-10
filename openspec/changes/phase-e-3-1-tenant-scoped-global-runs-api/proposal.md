# Proposal — Phase E.3-1 Tenant-scoped Global Runs API

**Change ID:** `phase-e-3-1-tenant-scoped-global-runs-api`

## Why

The Console currently reaches execution history only through an Agent-scoped endpoint. A unified
Operations view needs tenant-scoped discovery across Agents without weakening tenant isolation, RBAC,
or existing Run schemas.

## What Changes

- Add `GET /api/v1/runs` with optional `agent_id` and `status` filters, stable
  `created_at DESC, id DESC` keyset pagination, and `agent:read`.
- Add `GET /api/v1/runs/{run_id}` with a tenant-scoped lookup and non-leaking 404 behavior.
- Reuse `ExecutionRunResponse`, `ExecutionRunListData`, the existing cursor codec, and existing
  `ExecutionRunRepository`; no new persistence model.
- Add real PostgreSQL/HTTP tests for filters, pagination, validation, tenant isolation, and RBAC.
- Add OpenSpec delta for the new global execution-runs query capability.

## Non-Goals

- Console UI changes.
- Run retry or unknown-outcome remediation.
- New database migrations or indexes.
- New infrastructure, workers, queues, or Provider calls.
- Exposing `idempotency_key` or `provider_dispatched_at`.

## Impact

- Backend routes/repository only.
- Existing Agent-scoped execution routes remain unchanged.
- No schema, migration, RBAC permission, or credential change.
