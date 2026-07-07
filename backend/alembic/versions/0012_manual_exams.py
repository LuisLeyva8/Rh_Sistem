"""Exámenes técnicos manuales + calificación humana de abiertas

Revision ID: 0012_manual_exams
Revises: 0011_user_deactivated_by
Create Date: 2026-07-07

"""
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0012_manual_exams"
down_revision: str | None = "0011_user_deactivated_by"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

technical_exam_source = postgresql.ENUM(
    "ai", "manual", name="technical_exam_source", create_type=False
)


def upgrade() -> None:
    bind = op.get_bind()
    technical_exam_source.create(bind, checkfirst=True)

    op.add_column(
        "technical_exam",
        sa.Column(
            "source", technical_exam_source, nullable=False, server_default="ai"
        ),
    )

    op.execute("ALTER TYPE exam_result_status ADD VALUE IF NOT EXISTS 'pending_review'")


def downgrade() -> None:
    op.drop_column("technical_exam", "source")
    bind = op.get_bind()
    technical_exam_source.drop(bind, checkfirst=True)
    # El valor 'pending_review' de exam_result_status no se puede quitar en
    # Postgres; queda inofensivo en downgrade (mismo precedente de 0009).
