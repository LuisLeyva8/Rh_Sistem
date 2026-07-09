"""Cambio de contraseña obligatorio gestionado a nivel app (no Keycloak)

Revision ID: 0015_must_change_password
Revises: 0014_audit_log_retention
Create Date: 2026-07-07

"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0015_must_change_password"
down_revision: str | None = "0014_audit_log_retention"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "app_user",
        sa.Column(
            "must_change_password", sa.Boolean(), nullable=False, server_default="false"
        ),
    )


def downgrade() -> None:
    op.drop_column("app_user", "must_change_password")
