"""Estilo visual por tenant (neumorfismo, glassmorfismo, etc.)

Revision ID: 0016_tenant_theme_style
Revises: 0015_must_change_password
Create Date: 2026-07-10

"""
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0016_tenant_theme_style"
down_revision: str | None = "0015_must_change_password"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

tenant_theme_style = postgresql.ENUM(
    "minimalism",
    "neumorphism",
    "skeuomorphism",
    "aurora",
    "illustrative",
    "glassmorphism",
    "claymorphism",
    "liquid_glass",
    name="tenant_theme_style",
    create_type=False,
)


def upgrade() -> None:
    bind = op.get_bind()
    tenant_theme_style.create(bind, checkfirst=True)

    op.add_column(
        "tenant",
        sa.Column("theme_style", tenant_theme_style, nullable=False, server_default="minimalism"),
    )


def downgrade() -> None:
    op.drop_column("tenant", "theme_style")

    bind = op.get_bind()
    tenant_theme_style.drop(bind, checkfirst=True)
