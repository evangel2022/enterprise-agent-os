"""Add minimal OIDC identity lookup columns to users.

Revision ID: 0002_oidc_identity_columns
Revises: 0001_initial_tenancy
Create Date: 2026-11-05

This is the narrowly scoped Stage 2 prerequisite approved by the project owner
so that the runtime database role can receive column-level identity lookup
access. It does not add authentication, JIT provisioning, IdentityRepository
code, or any application OIDC behavior.

The columns are nullable for the migration because Phase 1-A has no federated
identity mappings. Provisioned users must receive both values before the later
IdentityRepository accepts their tokens. Uniqueness applies to the pair; NULL
values do not create a mapping.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002_oidc_identity_columns"
down_revision: str | None = "0001_initial_tenancy"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("users", sa.Column("oidc_issuer", sa.String(length=255), nullable=True))
    op.add_column("users", sa.Column("oidc_subject", sa.String(length=255), nullable=True))
    op.create_unique_constraint(
        "uq_users_oidc_identity",
        "users",
        ["oidc_issuer", "oidc_subject"],
    )


def downgrade() -> None:
    op.drop_constraint("uq_users_oidc_identity", "users", type_="unique")
    op.drop_column("users", "oidc_subject")
    op.drop_column("users", "oidc_issuer")
