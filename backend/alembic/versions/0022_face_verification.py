"""Verificación IA del conteo de rostros (evento multiple_faces)

Revision ID: 0022_face_verification
Revises: 0021_proctoring_media
Create Date: 2026-07-19

"""
from collections.abc import Sequence

from alembic import op

revision: str = "0022_face_verification"
down_revision: str | None = "0021_proctoring_media"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # No se puede usar el valor nuevo en la misma transacción en que se
    # agrega (ver 0020/0021).
    op.execute("ALTER TYPE ai_operation ADD VALUE IF NOT EXISTS 'face_verification'")


def downgrade() -> None:
    # 'face_verification' queda huérfano (Postgres no permite quitar
    # valores de un enum).
    pass
