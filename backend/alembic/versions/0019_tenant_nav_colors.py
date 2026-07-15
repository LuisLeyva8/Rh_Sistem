"""Override de color del nav lateral por tenant (fondo y texto)

Revision ID: 0019_tenant_nav_colors
Revises: 0018_tenant_text_colors
Create Date: 2026-07-14

"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0019_tenant_nav_colors"
down_revision: str | None = "0018_tenant_text_colors"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("tenant", sa.Column("nav_bg_color", sa.Text(), nullable=True))
    op.add_column("tenant", sa.Column("nav_text_color", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("tenant", "nav_text_color")
    op.drop_column("tenant", "nav_bg_color")
