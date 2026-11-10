# Proposal — Phase E.4-0 Operations Workbench Assessment

**Change ID:** `phase-e-4-0-operations-workbench-assessment`

## Why

The current Overview is an Agent-inventory summary, not a tenant-wide Agent Operations dashboard. It
does not include execution outcomes, success/failure rates, Unknown Outcome, latency, or approvals/audit.
A future E.4-1 workbench must not invent unavailable metrics or compute tenant totals from one page.

## What Changes

- Record the read-only E.4-0 assessment of existing Agent, Run, Event, Approval, Audit, and Console
  capabilities.
- Define a metrics data dictionary with source, formula, time range, denominator, and implementability.
- Propose a tenant-scoped Operations Overview and an E.4-1 staged implementation.
- Recommend a minimal server-side summary API rather than unbounded browser page aggregation.

This change adds planning/design artifacts only. No implementation is included.

## Non-Goals

- Implementing E.4-1.
- Adding Approval/Audit models or APIs.
- Adding migrations.
- Changing source, database, config, or tests.
- Showing Approvals/Audit numbers without real APIs.
