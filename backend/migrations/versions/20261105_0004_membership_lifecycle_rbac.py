"""Add membership lifecycle, five-role RBAC and history-preserving FKs.

Revision ID: 0004_membership_lifecycle_rbac
Revises: 0003_oidc_pair_constraint
Create Date: 2026-11-05

This migration is intentionally data-bearing-safe and transactional. It does not
modify the earlier migrations. A downgrade refuses when any membership row
exists, because dropping lifecycle columns would erase authorization history.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004_membership_lifecycle_rbac"
down_revision: str | None = "0003_oidc_pair_constraint"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ROLE_CHECK = "ck_tenant_memberships_role_allowed"
STATUS_CHECK = "ck_tenant_memberships_status_allowed"
REVOCATION_CHECK = "ck_tenant_memberships_revocation_consistent"
OLD_UNIQUE = "uq_tenant_memberships_tenant_user"
NEW_UNIQUE = "uq_tenant_memberships_current_tenant_user"
TENANT_FK = "fk_tenant_memberships_tenant_id_tenants"
USER_FK = "fk_tenant_memberships_user_id_users"
REVOKED_BY_FK = "fk_tenant_memberships_revoked_by_users"


def _validate_upgrade_data() -> None:
    bind = op.get_bind()
    invalid_roles = bind.scalar(
        sa.text(
            "SELECT count(*) FROM tenant_memberships "
            "WHERE role NOT IN ('owner','admin','member','viewer')"
        )
    )
    if invalid_roles:
        raise RuntimeError("Unexpected membership role values prevent Stage 4 migration.")
    duplicate_pairs = bind.scalar(
        sa.text(
            "SELECT count(*) FROM ("
            "SELECT tenant_id, user_id FROM tenant_memberships "
            "GROUP BY tenant_id, user_id HAVING count(*) > 1"
            ") AS duplicate_pairs"
        )
    )
    if duplicate_pairs:
        raise RuntimeError("Duplicate membership pairs prevent Stage 4 migration.")


def upgrade() -> None:
    _validate_upgrade_data()

    op.add_column(
        "tenant_memberships",
        sa.Column(
            "status",
            sa.String(length=20),
            nullable=False,
            server_default=sa.text("'active'"),
        ),
    )
    op.add_column(
        "tenant_memberships",
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column("tenant_memberships", sa.Column("revoked_by", sa.Uuid(), nullable=True))

    # The old CHECK would reject 'operator'. Drop it before converting legacy
    # member rows, then add the approved five-role CHECK only after conversion.
    op.execute(f"ALTER TABLE tenant_memberships DROP CONSTRAINT {ROLE_CHECK}")
    op.execute("UPDATE tenant_memberships SET role = 'operator' WHERE role = 'member'")
    op.execute(
        f"""
        ALTER TABLE tenant_memberships
        ADD CONSTRAINT {ROLE_CHECK}
        CHECK (role IN ('owner','admin','operator','auditor','viewer'))
        """
    )
    op.execute(
        f"""
        ALTER TABLE tenant_memberships
        ADD CONSTRAINT {STATUS_CHECK}
        CHECK (status IN ('active','suspended','revoked'))
        """
    )
    op.execute(
        f"""
        ALTER TABLE tenant_memberships
        ADD CONSTRAINT {REVOCATION_CHECK}
        CHECK (
            (status = 'revoked' AND revoked_at IS NOT NULL)
            OR
            (status <> 'revoked' AND revoked_at IS NULL AND revoked_by IS NULL)
        )
        """
    )

    # Create the partial unique index before dropping the full unique. The
    # current full constraint prevents duplicate active/suspended pairs.
    op.execute(
        f"""
        CREATE UNIQUE INDEX {NEW_UNIQUE}
        ON tenant_memberships (tenant_id, user_id)
        WHERE status <> 'revoked'
        """
    )
    op.execute(f"ALTER TABLE tenant_memberships DROP CONSTRAINT {OLD_UNIQUE}")

    op.execute(f"ALTER TABLE tenant_memberships DROP CONSTRAINT {TENANT_FK}")
    op.execute(f"ALTER TABLE tenant_memberships DROP CONSTRAINT {USER_FK}")
    op.execute(
        f"""
        ALTER TABLE tenant_memberships
        ADD CONSTRAINT {TENANT_FK}
        FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON DELETE RESTRICT
        """
    )
    op.execute(
        f"""
        ALTER TABLE tenant_memberships
        ADD CONSTRAINT {USER_FK}
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE RESTRICT
        """
    )
    op.execute(
        f"""
        ALTER TABLE tenant_memberships
        ADD CONSTRAINT {REVOKED_BY_FK}
        FOREIGN KEY (revoked_by) REFERENCES users(id) ON DELETE RESTRICT
        """
    )


def downgrade() -> None:
    bind = op.get_bind()
    membership_count = bind.scalar(sa.text("SELECT count(*) FROM tenant_memberships"))
    if membership_count:
        raise RuntimeError(
            "Refusing Stage 4 downgrade: membership rows/history exist. "
            "Preserve a backup and restore explicitly; do not drop lifecycle evidence."
        )

    op.execute(f"ALTER TABLE tenant_memberships DROP CONSTRAINT {REVOCATION_CHECK}")
    op.execute(f"ALTER TABLE tenant_memberships DROP CONSTRAINT {STATUS_CHECK}")
    op.execute(f"ALTER TABLE tenant_memberships DROP CONSTRAINT {ROLE_CHECK}")
    op.execute(f"ALTER TABLE tenant_memberships DROP CONSTRAINT {REVOKED_BY_FK}")
    op.execute(f"ALTER TABLE tenant_memberships DROP CONSTRAINT {TENANT_FK}")
    op.execute(f"ALTER TABLE tenant_memberships DROP CONSTRAINT {USER_FK}")
    op.execute(f"DROP INDEX {NEW_UNIQUE}")
    op.execute(
        f"""
        ALTER TABLE tenant_memberships
        ADD CONSTRAINT {OLD_UNIQUE} UNIQUE (tenant_id, user_id)
        """
    )
    op.execute(
        f"""
        ALTER TABLE tenant_memberships
        ADD CONSTRAINT {TENANT_FK}
        FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON DELETE CASCADE
        """
    )
    op.execute(
        f"""
        ALTER TABLE tenant_memberships
        ADD CONSTRAINT {USER_FK}
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        """
    )
    op.execute(
        f"""
        ALTER TABLE tenant_memberships
        ADD CONSTRAINT {ROLE_CHECK}
        CHECK (role IN ('owner','admin','member','viewer'))
        """
    )
    op.drop_column("tenant_memberships", "revoked_by")
    op.drop_column("tenant_memberships", "revoked_at")
    op.drop_column("tenant_memberships", "status")
