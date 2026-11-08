# Phase 1-A Foundation Specification

**Status:** Implemented baseline  
**Date:** 2026-11-05  
**Change:** `phase-1-a-foundation`

## Purpose

Define a runnable, secure-by-omission enterprise agent governance foundation with a polished React
Console, a real FastAPI service, tenancy persistence groundwork, and a local PostgreSQL/Redis/OPA
topology.

## Requirements

### R1 — Monorepo foundation

The repository SHALL provide a pnpm workspace for the Console and shared packages, and a Python 3.13
backend with locked dependencies. It SHALL include docs, OpenSpec artifacts, scripts, CI, and Docker
Compose configuration.

#### Scenario: Fresh developer bootstrap

- **WHEN** a developer with the documented prerequisites runs the bootstrap script
- **THEN** `.env` is created with a random local database password and no secret is printed
- **AND** dependencies install from frozen lockfiles
- **AND** no tracked file contains the generated secret

### R2 — Apple-style Console shell

The Console SHALL use a light macOS-inspired design system with a responsive sidebar, sticky top bar,
skip link, semantic landmarks, visible keyboard focus, and accessible dialogs/tabs/tooltips.

#### Scenario: Mobile navigation

- **WHEN** a user at a 390 px viewport opens navigation
- **THEN** a modal drawer with focus management is shown
- **AND** selecting a destination closes the drawer and renders that page
- **AND** Escape closes the drawer

### R3 — Overview

The Overview SHALL display actual dependency readiness and agent seed statistics derived from the API.
It SHALL use Recharts for the status distribution and SHALL provide loading/error states.

#### Scenario: Healthy workspace

- **WHEN** the API and all dependencies are healthy
- **THEN** the Overview shows “All systems ready”
- **AND** PostgreSQL, Redis, and OPA are each shown with live latency
- **AND** seed counts and status distribution match the API response

### R4 — Agents and Agent Detail

Agents SHALL support search and filtering with URL state. Agent Detail SHALL load from the real API,
display declared tools, and clearly mark read-only/seed status.

#### Scenario: Find and inspect a record

- **WHEN** the user searches for “reconciliation” and applies the filter
- **THEN** only the matching seed record is listed
- **AND** selecting it opens an API-backed detail page
- **AND** declared tools are visible under the tools tab
- **AND** execution/registration controls are disabled with an explanation

### R5 — Honest unimplemented modules

Tools & MCP, Policies, Runs & Traces, Approvals, and Audit SHALL show a visible not-implemented state,
planned scope, and no fabricated data or working controls.

#### Scenario: Visit Policies

- **WHEN** the user navigates to Policies
- **THEN** the page states that Policies is not part of Phase 1-A
- **AND** it states no data is requested, generated, or displayed
- **AND** no policy counts, policy records, or apply actions are shown

### R6 — API contract and health

The API SHALL use uniform success/error envelopes with request IDs. Liveness SHALL not assert
dependency health. Readiness SHALL actively probe PostgreSQL, Redis, and OPA and return 503 when any
dependency is down.

#### Scenario: OPA unavailable

- **GIVEN** PostgreSQL and Redis are healthy but OPA is unavailable
- **WHEN** `/api/v1/health/ready` is requested
- **THEN** HTTP 503 is returned
- **AND** the error details identify OPA as down
- **AND** liveness still returns HTTP 200

### R7 — Tenancy schema and security boundary

The initial migration SHALL create only `tenants`, `users`, and `tenant_memberships`, each with UUID
PKs and timestamps. It SHALL reserve RLS for memberships. No default administrator, auth backdoor,
committed password, or tenant-scoped public route SHALL exist.

#### Scenario: Inspect the database

- **WHEN** Alembic head is applied to an empty PostgreSQL 16 database
- **THEN** exactly the three tenancy tables exist in the application schema
- **AND** membership has a unique tenant/user constraint
- **AND** RLS is enabled and forced with a tenant policy
- **AND** all three tables have no seed rows

### R8 — Local infrastructure

Compose SHALL provide PostgreSQL 16, Redis 7.4, and OPA 1.22.0 with health checks and service
dependencies. API and Console SHALL support optional containerized profiles.

#### Scenario: Local dependency startup

- **WHEN** `docker compose up -d --wait postgres redis opa` succeeds
- **THEN** each service reports healthy
- **AND** the API readiness endpoint reports all three up

### R9 — Quality gates

The repository SHALL pass ESLint, Prettier, TypeScript strict checking, Ruff check/format, pytest,
Vitest, Playwright, production build, and CI configuration validation.

#### Scenario: Merge candidate

- **WHEN** CI runs on a pull request
- **THEN** frontend, backend, and real-stack E2E jobs execute
- **AND** failures block the workflow

## Out of scope

Agent runtime, multi-agent orchestration, MCP gateway, OPA policy management, approvals, audit evidence,
authentication, Keycloak, MinIO, OpenTelemetry, Kubernetes, and production hardening.

## Acceptance evidence

`docs/VERIFICATION.md` records actual executed results and any environment limitations.
