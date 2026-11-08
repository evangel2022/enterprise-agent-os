"""Add DeepSeek run metadata and allow validated Agent runtime configuration.

Revision ID: 0011_deepseek_runtime_metadata
Revises: 0010_exec_run_insert_grant
Create Date: 2026-11-08
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "0011_deepseek_runtime_metadata"
down_revision: str | None = "0010_exec_run_insert_grant"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        ALTER TABLE public.execution_runs
        ADD COLUMN provider VARCHAR(32),
        ADD COLUMN model VARCHAR(80),
        ADD COLUMN provider_request_id VARCHAR(128),
        ADD COLUMN prompt_tokens INTEGER,
        ADD COLUMN completion_tokens INTEGER,
        ADD COLUMN total_tokens INTEGER,
        ADD COLUMN latency_ms INTEGER
        """
    )
    op.execute(
        """
        ALTER TABLE public.execution_runs
        ADD CONSTRAINT execution_runs_token_counts_nonnegative CHECK (
            (prompt_tokens IS NULL OR prompt_tokens >= 0)
            AND (completion_tokens IS NULL OR completion_tokens >= 0)
            AND (total_tokens IS NULL OR total_tokens >= 0)
            AND (latency_ms IS NULL OR latency_ms >= 0)
        )
        """
    )
    op.execute(
        "GRANT SELECT (provider,model,provider_request_id,prompt_tokens,"
        "completion_tokens,total_tokens,latency_ms) "
        "ON TABLE public.execution_runs TO eaos_app"
    )
    op.execute(
        "GRANT UPDATE (provider,model,provider_request_id,prompt_tokens,"
        "completion_tokens,total_tokens,latency_ms) "
        "ON TABLE public.execution_runs TO eaos_app"
    )
    op.execute(
        "ALTER TABLE public.agents "
        "DROP CONSTRAINT ck_agents_configuration_allowed_top_level"
    )
    op.execute(
        """
        ALTER TABLE public.agents
        ADD CONSTRAINT ck_agents_configuration_allowed_top_level CHECK (
            (configuration - 'schema_version' - 'tags' - 'declared_tools' - 'runtime')
            = '{}'::jsonb
        )
        """
    )


def downgrade() -> None:
    op.execute(
        "ALTER TABLE public.agents "
        "DROP CONSTRAINT ck_agents_configuration_allowed_top_level"
    )
    op.execute(
        """
        ALTER TABLE public.agents
        ADD CONSTRAINT ck_agents_configuration_allowed_top_level CHECK (
            (configuration - 'schema_version' - 'tags' - 'declared_tools')
            = '{}'::jsonb
        )
        """
    )
    op.execute(
        "ALTER TABLE public.execution_runs "
        "DROP CONSTRAINT execution_runs_token_counts_nonnegative"
    )
    op.execute(
        """
        ALTER TABLE public.execution_runs
        DROP COLUMN provider,
        DROP COLUMN model,
        DROP COLUMN provider_request_id,
        DROP COLUMN prompt_tokens,
        DROP COLUMN completion_tokens,
        DROP COLUMN total_tokens,
        DROP COLUMN latency_ms
        """
    )
