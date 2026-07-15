"""Colores de texto por tenant (título, subtítulo, botón, campo)

Revision ID: 0018_tenant_text_colors
Revises: 0017_tenant_text_size
Create Date: 2026-07-14

"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0018_tenant_text_colors"
down_revision: str | None = "0017_tenant_text_size"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("tenant", sa.Column("title_color", sa.Text(), nullable=True))
    op.add_column("tenant", sa.Column("subtitle_color", sa.Text(), nullable=True))
    op.add_column("tenant", sa.Column("button_text_color", sa.Text(), nullable=True))
    op.add_column("tenant", sa.Column("input_text_color", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("tenant", "input_text_color")
    op.drop_column("tenant", "button_text_color")
    op.drop_column("tenant", "subtitle_color")
    op.drop_column("tenant", "title_color")
