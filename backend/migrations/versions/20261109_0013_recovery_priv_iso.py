"""Isolate recovery maintenance privileges from the API role.

Revision ID: 0013_recovery_priv_iso
Revises: 0012_execution_reliability
Create Date: 2026-11-09
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "0013_recovery_priv_iso"
down_revision: str | None = "0012_execution_reliability"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

OWNER_ROLE = "eaos_recovery_owner"
WORKER_ROLE = "eaos_recovery"


def upgrade() -> None:
    # Roles are intentionally login-less for the function owner, and the worker
    # role has no password until a separate protected provisioning step runs.
    op.execute(
        f"""
        DO $$
        BEGIN
            IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{OWNER_ROLE}') THEN
                CREATE ROLE {OWNER_ROLE} NOLOGIN;
            END IF;
            ALTER ROLE {OWNER_ROLE}
                NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS NOLOGIN;
        END
        $$;
        """
    )
    op.execute(
        f"""
        DO $$
        BEGIN
            IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{WORKER_ROLE}') THEN
                CREATE ROLE {WORKER_ROLE} LOGIN;
            END IF;
            ALTER ROLE {WORKER_ROLE}
                NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS LOGIN;
        END
        $$;
        """
    )
    op.execute(f"GRANT USAGE ON SCHEMA public TO {OWNER_ROLE}, {WORKER_ROLE}")

    # The owner is not a table owner and cannot bypass RLS. These restrictive
    # system policies are only reachable through the owner's SECURITY DEFINER
    # function; the worker has no direct table privileges.
    op.execute(
        "DROP POLICY IF EXISTS execution_runs_recovery_owner_select "
        "ON public.execution_runs"
    )
    op.execute(
        f"""
        CREATE POLICY execution_runs_recovery_owner_select
        ON public.execution_runs
        FOR SELECT
        TO {OWNER_ROLE}
        USING (true)
        """
    )
    op.execute(
        "DROP POLICY IF EXISTS execution_runs_recovery_owner_update "
        "ON public.execution_runs"
    )
    op.execute(
        f"""
        CREATE POLICY execution_runs_recovery_owner_update
        ON public.execution_runs
        FOR UPDATE
        TO {OWNER_ROLE}
        USING (true)
        WITH CHECK (true)
        """
    )

    op.execute(
        f"GRANT SELECT (status,created_at,started_at,provider_dispatched_at) "
        f"ON TABLE public.execution_runs TO {OWNER_ROLE}"
    )
    op.execute(
        f"GRANT UPDATE (status,error,started_at,completed_at) "
        f"ON TABLE public.execution_runs TO {OWNER_ROLE}"
    )

    # Retire the vulnerable caller-controlled two-argument function.
    op.execute(
        "DROP FUNCTION IF EXISTS public.recover_stale_execution_runs(TIMESTAMPTZ,TIMESTAMPTZ)"
    )

    op.execute(
        """
        CREATE FUNCTION public.recover_stale_execution_runs()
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
            queued_before TIMESTAMPTZ := now() - interval '300 seconds';
            running_before TIMESTAMPTZ := now() - interval '900 seconds';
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
        f"ALTER FUNCTION public.recover_stale_execution_runs() OWNER TO {OWNER_ROLE}"
    )
    op.execute(
        "REVOKE ALL ON FUNCTION public.recover_stale_execution_runs() FROM PUBLIC"
    )
    op.execute(
        "REVOKE ALL ON FUNCTION public.recover_stale_execution_runs() FROM eaos_app"
    )
    op.execute(
        f"GRANT EXECUTE ON FUNCTION public.recover_stale_execution_runs() TO {WORKER_ROLE}"
    )


def downgrade() -> None:
    # Fail closed. Reintroducing the old caller-controlled function or the old
    # eaos_app EXECUTE grant would restore the exact vulnerability this revision
    # removes. There is no safe automatic downgrade.
    raise RuntimeError(
        "0013_recovery_priv_iso is forward-only; "
        "downgrade is intentionally blocked to preserve least privilege."
    )
