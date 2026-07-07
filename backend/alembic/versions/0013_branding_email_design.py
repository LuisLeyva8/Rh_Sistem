"""Branding de tenant (colores) + diseño visual de correo

Revision ID: 0013_branding_email_design
Revises: 0012_manual_exams
Create Date: 2026-07-07

"""
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0013_branding_email_design"
down_revision: str | None = "0012_manual_exams"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

email_design = postgresql.ENUM(
    "classic", "modern", "minimal", name="email_design", create_type=False
)


def upgrade() -> None:
    bind = op.get_bind()
    email_design.create(bind, checkfirst=True)

    op.add_column("tenant", sa.Column("primary_color", sa.Text(), nullable=True))
    op.add_column("tenant", sa.Column("secondary_color", sa.Text(), nullable=True))

    op.add_column(
        "message_template",
        sa.Column("design", email_design, nullable=False, server_default="classic"),
    )
    op.add_column(
        "message",
        sa.Column("design", email_design, nullable=False, server_default="classic"),
    )


def downgrade() -> None:
    op.drop_column("message", "design")
    op.drop_column("message_template", "design")
    op.drop_column("tenant", "secondary_color")
    op.drop_column("tenant", "primary_color")

    bind = op.get_bind()
    email_design.drop(bind, checkfirst=True)
