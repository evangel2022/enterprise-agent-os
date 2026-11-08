"""Grant table-level INSERT required for execution_runs insert/returning.

Column-level grants alone do not satisfy PostgreSQL's INSERT privilege check on
this table in the current runtime role configuration. RLS and the immutable-field
trigger remain the authorization/immutability boundaries.

Revision ID: 0010_exec_run_insert_grant
Revises: 0009_exec_ts_grants
Create Date: 2026-11-08
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "0010_exec_run_insert_grant"
down_revision: str | None = "0009_exec_ts_grants"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("GRANT INSERT ON TABLE public.execution_runs TO eaos_app")


def downgrade() -> None:
    op.execute("REVOKE INSERT ON TABLE public.execution_runs FROM eaos_app")
