"""Execution reliability: idempotency, dispatch marker, recovery and transitions.

Revision ID: 0012_execution_reliability
Revises: 0011_deepseek_runtime_metadata
Create Date: 2026-11-09
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "0012_execution_reliability"
down_revision: str | None = "0011_deepseek_runtime_metadata"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        ALTER TABLE public.execution_runs
        ADD COLUMN provider_dispatched_at TIMESTAMPTZ NULL,
        ADD COLUMN idempotency_key VARCHAR(128) NULL
        """
    )
    op.execute(
        """
        CREATE UNIQUE INDEX uq_execution_runs_idempotency
        ON public.execution_runs (tenant_id, actor_user_id, idempotency_key)
        WHERE idempotency_key IS NOT NULL
        """
    )
    op.execute(
        """
        CREATE INDEX ix_execution_runs_status_created
        ON public.execution_runs (status, created_at)
        """
    )
    op.execute(
        """
        CREATE INDEX ix_execution_runs_status_started
        ON public.execution_runs (status, started_at)
        """
    )
    op.execute(
        "GRANT SELECT (provider_dispatched_at,idempotency_key) "
        "ON TABLE public.execution_runs TO eaos_app"
    )
    op.execute(
        "GRANT UPDATE (provider_dispatched_at) ON TABLE public.execution_runs TO eaos_app"
    )

    # Application stores use conditional updates, but the database is the final
    # guard against terminal-state regression.
    op.execute(
        """
        CREATE FUNCTION public.validate_execution_run_status_transition()
        RETURNS trigger
        LANGUAGE plpgsql
        AS $$
        BEGIN
            IF NEW.status IS DISTINCT FROM OLD.status THEN
                IF (OLD.status = 'queued' AND NEW.status IN ('running', 'failed'))
                   OR (OLD.status = 'running' AND NEW.status IN ('succeeded', 'failed'))
                THEN
                    RETURN NEW;
                END IF;
                RAISE EXCEPTION
                    'invalid execution run status transition: % -> %',
                    OLD.status, NEW.status;
            END IF;
            RETURN NEW;
        END;
        $$;
        """
    )
    op.execute(
        """
        CREATE TRIGGER execution_runs_status_transition
        BEFORE UPDATE OF status ON public.execution_runs
        FOR EACH ROW EXECUTE FUNCTION public.validate_execution_run_status_transition();
        """
    )

    # Recovery is a deliberately narrow SECURITY DEFINER maintenance path. It
    # can only transition stale non-terminal rows to failed and returns counts;
    # normal API access remains governed by the existing RLS policies.
    op.execute(
        """
        CREATE FUNCTION public.recover_stale_execution_runs(
            queued_before TIMESTAMPTZ,
            running_before TIMESTAMPTZ
        )
        RETURNS TABLE (
            queued_recovered BIGINT,
            running_before_dispatch BIGINT,
            outcome_unknown BIGINT
        )
        LANGUAGE plpgsql
        SECURITY DEFINER
        SET search_path = pg_catalog, public
        AS $$
        DECLARE
            queued_count BIGINT := 0;
            before_dispatch_count BIGINT := 0;
            unknown_count BIGINT := 0;
        BEGIN
            WITH updated AS (
                UPDATE public.execution_runs
                SET status = 'failed',
                    error = jsonb_build_object(
                        'code', 'execution_interrupted_before_dispatch',
                        'message', 'Execution interrupted before provider dispatch.'
                    ),
                    started_at = COALESCE(started_at, created_at),
                    completed_at = now()
                WHERE status = 'queued'
                  AND created_at < queued_before
                RETURNING 1
            )
            SELECT count(*) INTO queued_count FROM updated;

            WITH updated AS (
                UPDATE public.execution_runs
                SET status = 'failed',
                    error = jsonb_build_object(
                        'code', 'execution_interrupted_before_dispatch',
                        'message', 'Execution interrupted before provider dispatch.'
                    ),
                    started_at = COALESCE(started_at, created_at),
                    completed_at = now()
                WHERE status = 'running'
                  AND started_at < running_before
                  AND provider_dispatched_at IS NULL
                RETURNING 1
            )
            SELECT count(*) INTO before_dispatch_count FROM updated;

            WITH updated AS (
                UPDATE public.execution_runs
                SET status = 'failed',
                    error = jsonb_build_object(
                        'code', 'execution_interrupted_outcome_unknown',
                        'message', 'Execution was dispatched but its outcome is unknown.'
                    ),
                    completed_at = now()
                WHERE status = 'running'
                  AND started_at < running_before
                  AND provider_dispatched_at IS NOT NULL
                RETURNING 1
            )
            SELECT count(*) INTO unknown_count FROM updated;

            RETURN QUERY SELECT queued_count, before_dispatch_count, unknown_count;
        END;
        $$;
        """
    )
    op.execute(
        """
        REVOKE ALL ON FUNCTION public.recover_stale_execution_runs(
            TIMESTAMPTZ, TIMESTAMPTZ
        ) FROM PUBLIC
        """
    )
    op.execute(
        """
        GRANT EXECUTE ON FUNCTION public.recover_stale_execution_runs(
            TIMESTAMPTZ, TIMESTAMPTZ
        ) TO eaos_app
        """
    )


def downgrade() -> None:
    op.execute(
        """
        REVOKE EXECUTE ON FUNCTION public.recover_stale_execution_runs(
            TIMESTAMPTZ, TIMESTAMPTZ
        ) FROM eaos_app
        """
    )
    op.execute(
        "DROP FUNCTION IF EXISTS public.recover_stale_execution_runs(TIMESTAMPTZ, TIMESTAMPTZ)"
    )
    op.execute(
        "DROP TRIGGER IF EXISTS execution_runs_status_transition ON public.execution_runs"
    )
    op.execute("DROP FUNCTION IF EXISTS public.validate_execution_run_status_transition()")
    op.execute("DROP INDEX IF EXISTS public.ix_execution_runs_status_started")
    op.execute("DROP INDEX IF EXISTS public.ix_execution_runs_status_created")
    op.execute("DROP INDEX IF EXISTS public.uq_execution_runs_idempotency")
    op.execute(
        """
        ALTER TABLE public.execution_runs
        DROP COLUMN provider_dispatched_at,
        DROP COLUMN idempotency_key
        """
    )
