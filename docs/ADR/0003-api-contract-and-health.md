# ADR-0003: FastAPI foundation, response envelopes, and health semantics

- **Status:** Accepted
- **Date:** 2026-11-05
- **Phase:** 1-A

> **Historical note:** the Python 3.12 decision recorded here was later migrated to the Python 3.13
> project target; see [ADR-0015](0015-python-313-security-exception.md). Other decisions remain
> historical.

## Context

The foundation needs a stable API contract that later identity, policy, and runtime modules can extend
without changing consumers. It also needs health behavior that operators can trust. A health endpoint
that always returns `200 healthy` would hide outages, and a liveness endpoint that probes dependencies
would cause container orchestration to restart unnecessarily during a database incident.

## Decision

- Python 3.12, Pydantic 2, SQLAlchemy 2.0 async with asyncpg, Alembic, FastAPI 0.116.
- Pydantic Settings loads the root `.env`; the database password is a required `SecretStr` and is
  URL-encoded when constructing the DSN.
- All success responses use `ApiEnvelope[T]`; all error responses use `ErrorEnvelope`.
- Both envelopes contain `request_id` and a UTC timestamp.
- `RequestContextMiddleware` accepts only bounded header-safe incoming IDs, otherwise generates a
  UUID; it echoes `X-Request-ID` and adds security headers.
- `/health` is process liveness only.
- `/health/ready` concurrently probes PostgreSQL, Redis, and OPA with bounded timeouts. It returns
  503 and per-dependency checks if any dependency is unavailable.
- Probe failures are logged with server details; public responses receive generic dependency failure
  detail text.
- Validation errors are normalized, and submitted input is not echoed.
- Generic exceptions are logged and return a 500 envelope without internal details.

## Consequences

**Positive**

- Consumers have one predictable parsing path.
- Readiness failures can drive load-balancer/orchestrator routing without falsely killing liveness.
- Request correlation supports future tracing and support diagnostics.
- No database or infrastructure internals leak to clients.

**Negative**

- The API is slightly more verbose than direct model responses.
- 503 readiness errors require frontend handling to display individual checks.
- Local startup requires a database password even for liveness-only browsing; this is intentional
  fail-closed configuration.

## Alternatives considered

- FastAPI default status codes without envelopes: rejected for inconsistent error shapes.
- Readiness returning 200 with a degraded body: rejected because load balancers treat 200 as ready.
- Liveness probing dependencies: rejected; that conflates process health with service readiness.
