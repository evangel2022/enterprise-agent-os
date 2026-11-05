"""Require OIDC issuer and subject to be supplied as a pair.

Revision ID: 0003_oidc_pair_constraint
Revises: 0002_oidc_identity_columns
Create Date: 2026-11-05

The earlier unique constraint permits multiple NULL mappings, which is intended
for unprovisioned Phase 1-A users. This check prevents a half-configured
identity mapping where only the issuer or only the subject is present.
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "0003_oidc_pair_constraint"
down_revision: str | None = "0002_oidc_identity_columns"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        ALTER TABLE users
        ADD CONSTRAINT ck_users_oidc_identity_pair
        CHECK (
            (oidc_issuer IS NULL AND oidc_subject IS NULL)
            OR
            (oidc_issuer IS NOT NULL AND oidc_subject IS NOT NULL)
        )
        """
    )


def downgrade() -> None:
    op.execute("ALTER TABLE users DROP CONSTRAINT ck_users_oidc_identity_pair")
