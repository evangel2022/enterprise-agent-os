"""Grant nullable run timestamp columns needed by ORM inserts.

Revision ID: 0009_exec_ts_grants
Revises: 0008_execution_runs
Create Date: 2026-11-08
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "0009_exec_ts_grants"
down_revision: str | None = "0008_execution_runs"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        "GRANT INSERT (started_at,completed_at) ON TABLE public.execution_runs TO eaos_app"
    )


def downgrade() -> None:
    op.execute(
        "REVOKE INSERT (started_at,completed_at) ON TABLE public.execution_runs FROM eaos_app"
    )
