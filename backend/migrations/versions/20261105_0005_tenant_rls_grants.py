"""Apply Stage 4 tenant/membership RLS and minimum column grants.

Revision ID: 0005_tenant_rls_grants
Revises: 0004_membership_lifecycle_rbac
Create Date: 2026-11-05

The old FOR ALL membership policy is dropped before access is granted. New
policies are user-scoped; tenant discovery does not require eaos.tenant_id.
Downgrade restores the Stage 3 security posture.
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "0005_tenant_rls_grants"
down_revision: str | None = "0004_membership_lifecycle_rbac"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

OLD_MEMBERSHIP_POLICY = "tenant_memberships_tenant_isolation"
MEMBERSHIP_SELECT = "tenant_memberships_self_select"
MEMBERSHIP_INSERT = "tenant_memberships_no_insert"
MEMBERSHIP_UPDATE = "tenant_memberships_no_update"
MEMBERSHIP_DELETE = "tenant_memberships_no_delete"
TENANT_SELECT = "tenants_self_membership_select"
TENANT_INSERT = "tenants_no_insert"
TENANT_UPDATE = "tenants_no_update"
TENANT_DELETE = "tenants_no_delete"


def _revoke_all_access() -> None:
    for table in ("tenants", "tenant_memberships", "alembic_version"):
        op.execute(f"REVOKE ALL PRIVILEGES ON TABLE public.{table} FROM eaos_app, PUBLIC")
    op.execute("REVOKE ALL PRIVILEGES ON TABLE public.users FROM eaos_app, PUBLIC")
    op.execute(
        "REVOKE SELECT (id, oidc_issuer, oidc_subject, is_active) "
        "ON TABLE public.users FROM eaos_app"
    )
    op.execute(
        "REVOKE SELECT (id, tenant_id, user_id, role, status) "
        "ON TABLE public.tenant_memberships FROM eaos_app"
    )
    op.execute("REVOKE SELECT (id, slug, name, status) ON TABLE public.tenants FROM eaos_app")


def _grant_minimum_columns() -> None:
    op.execute(
        "GRANT SELECT (id, tenant_id, user_id, role, status) "
        "ON TABLE public.tenant_memberships TO eaos_app"
    )
    op.execute("GRANT SELECT (id, slug, name, status) ON TABLE public.tenants TO eaos_app")
    op.execute(
        "GRANT SELECT (id, oidc_issuer, oidc_subject, is_active) ON TABLE public.users TO eaos_app"
    )


def upgrade() -> None:
    # Remove legacy table-level access first; table SELECT would bypass the
    # column-level intent even if column grants are narrow.
    _revoke_all_access()

    # The old FOR ALL policy would OR with a new permissive SELECT policy.
    # Drop it before any app role access is restored.
    op.execute(f"DROP POLICY IF EXISTS {OLD_MEMBERSHIP_POLICY} ON public.tenant_memberships")

    op.execute("ALTER TABLE public.tenant_memberships ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE public.tenant_memberships FORCE ROW LEVEL SECURITY")

    op.execute(
        f"""
        CREATE POLICY {MEMBERSHIP_SELECT}
        ON public.tenant_memberships
        FOR SELECT
        TO eaos_app
        USING (
            user_id = NULLIF(current_setting('eaos.user_id', true), '')::uuid
        )
        """
    )
    op.execute(
        f"""
        CREATE POLICY {MEMBERSHIP_INSERT}
        ON public.tenant_memberships
        AS RESTRICTIVE
        FOR INSERT
        TO eaos_app
        WITH CHECK (false)
        """
    )
    op.execute(
        f"""
        CREATE POLICY {MEMBERSHIP_UPDATE}
        ON public.tenant_memberships
        AS RESTRICTIVE
        FOR UPDATE
        TO eaos_app
        USING (false)
        WITH CHECK (false)
        """
    )
    op.execute(
        f"""
        CREATE POLICY {MEMBERSHIP_DELETE}
        ON public.tenant_memberships
        AS RESTRICTIVE
        FOR DELETE
        TO eaos_app
        USING (false)
        """
    )

    op.execute("ALTER TABLE public.tenants ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE public.tenants FORCE ROW LEVEL SECURITY")
    op.execute(
        f"""
        CREATE POLICY {TENANT_SELECT}
        ON public.tenants
        FOR SELECT
        TO eaos_app
        USING (
            status = 'active'
            AND EXISTS (
                SELECT 1
                FROM public.tenant_memberships AS membership
                WHERE membership.tenant_id = public.tenants.id
                  AND membership.user_id = NULLIF(
                      current_setting('eaos.user_id', true), ''
                  )::uuid
                  AND membership.status = 'active'
            )
        )
        """
    )
    op.execute(
        f"""
        CREATE POLICY {TENANT_INSERT}
        ON public.tenants
        AS RESTRICTIVE
        FOR INSERT
        TO eaos_app
        WITH CHECK (false)
        """
    )
    op.execute(
        f"""
        CREATE POLICY {TENANT_UPDATE}
        ON public.tenants
        AS RESTRICTIVE
        FOR UPDATE
        TO eaos_app
        USING (false)
        WITH CHECK (false)
        """
    )
    op.execute(
        f"""
        CREATE POLICY {TENANT_DELETE}
        ON public.tenants
        AS RESTRICTIVE
        FOR DELETE
        TO eaos_app
        USING (false)
        """
    )

    _grant_minimum_columns()


def downgrade() -> None:
    _revoke_all_access()

    for policy in (TENANT_SELECT, TENANT_INSERT, TENANT_UPDATE, TENANT_DELETE):
        op.execute(f"DROP POLICY IF EXISTS {policy} ON public.tenants")
    op.execute("ALTER TABLE public.tenants NO FORCE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE public.tenants DISABLE ROW LEVEL SECURITY")

    for policy in (MEMBERSHIP_SELECT, MEMBERSHIP_INSERT, MEMBERSHIP_UPDATE, MEMBERSHIP_DELETE):
        op.execute(f"DROP POLICY IF EXISTS {policy} ON public.tenant_memberships")

    # Restore the exact Stage 3 membership policy. Membership RLS stays enabled
    # and forced, but eaos_app has no membership/tenant grants after this point.
    op.execute(
        f"""
        CREATE POLICY {OLD_MEMBERSHIP_POLICY}
        ON public.tenant_memberships
        FOR ALL
        TO public
        USING (
            tenant_id = NULLIF(current_setting('eaos.tenant_id', true), '')::uuid
        )
        WITH CHECK (
            tenant_id = NULLIF(current_setting('eaos.tenant_id', true), '')::uuid
        )
        """
    )
    op.execute("ALTER TABLE public.tenant_memberships ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE public.tenant_memberships FORCE ROW LEVEL SECURITY")

    op.execute(
        "GRANT SELECT (id, oidc_issuer, oidc_subject, is_active) ON TABLE public.users TO eaos_app"
    )
