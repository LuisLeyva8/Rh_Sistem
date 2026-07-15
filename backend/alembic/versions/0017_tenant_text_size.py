"""Tamaño de texto por tenant (chico/mediano/grande)

Revision ID: 0017_tenant_text_size
Revises: 0016_tenant_theme_style
Create Date: 2026-07-10

"""
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0017_tenant_text_size"
down_revision: str | None = "0016_tenant_theme_style"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

tenant_text_size = postgresql.ENUM(
    "small",
    "medium",
    "large",
    name="tenant_text_size",
    create_type=False,
)


def upgrade() -> None:
    bind = op.get_bind()
    tenant_text_size.create(bind, checkfirst=True)

    op.add_column(
        "tenant",
        sa.Column("text_size", tenant_text_size, nullable=False, server_default="medium"),
    )


def downgrade() -> None:
    op.drop_column("tenant", "text_size")

    bind = op.get_bind()
    tenant_text_size.drop(bind, checkfirst=True)
