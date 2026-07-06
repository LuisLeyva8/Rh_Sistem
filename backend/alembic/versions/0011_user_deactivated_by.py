"""Rastrea qué rol desactivó a un usuario (control de reactivación)

Revision ID: 0011_user_deactivated_by
Revises: 0010_audit_log
Create Date: 2026-07-06

"""
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0011_user_deactivated_by"
down_revision: str | None = "0010_audit_log"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

user_role = postgresql.ENUM(
    "super_admin", "tenant_admin", "rh", "interviewer", name="user_role", create_type=False
)


def upgrade() -> None:
    op.add_column("app_user", sa.Column("deactivated_by", user_role, nullable=True))


def downgrade() -> None:
    op.drop_column("app_user", "deactivated_by")
