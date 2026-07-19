"""Proctoring: video (segmentos subidos por streaming) + soporte psicométrico

Revision ID: 0021_proctoring_media
Revises: 0020_email_verification
Create Date: 2026-07-18

"""
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0021_proctoring_media"
down_revision: str | None = "0020_email_verification"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

proctoring_video_status = postgresql.ENUM(
    "not_recorded",
    "recording",
    "consolidating",
    "ready",
    "failed",
    name="proctoring_video_status",
    create_type=False,
)


def upgrade() -> None:
    bind = op.get_bind()
    proctoring_video_status.create(bind, checkfirst=True)

    # No se puede usar un valor nuevo de enum en la misma transacción en que
    # se agrega; esta migración solo los agrega (ver 0020).
    op.execute("ALTER TYPE proctoring_event_type ADD VALUE IF NOT EXISTS 'voice_detected'")
    op.execute("ALTER TYPE proctoring_event_type ADD VALUE IF NOT EXISTS 'camera_lost'")

    # Antes solo colgaba de un examen técnico; ahora también de un
    # psicométrico (exactamente uno de los dos, ver CHECK abajo).
    op.alter_column("proctoring_session", "exam_result_id", nullable=True)
    op.add_column(
        "proctoring_session",
        sa.Column(
            "psychometric_result_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("psychometric_result.id", ondelete="CASCADE"),
            nullable=True,
        ),
    )
    op.create_index(
        "ix_proctoring_session_psychometric_result_id",
        "proctoring_session",
        ["psychometric_result_id"],
    )
    op.create_check_constraint(
        "ck_proctoring_session_subject_xor",
        "proctoring_session",
        "(exam_result_id IS NOT NULL)::int + (psychometric_result_id IS NOT NULL)::int = 1",
    )

    op.add_column(
        "proctoring_session",
        sa.Column(
            "video_status",
            proctoring_video_status,
            nullable=False,
            server_default="not_recorded",
        ),
    )
    op.add_column(
        "proctoring_session",
        sa.Column("consolidated_video_keys", postgresql.JSONB(), nullable=True),
    )

    op.create_table(
        "proctoring_video_segment",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "tenant_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tenant.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "session_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("proctoring_session.id", ondelete="CASCADE"),
            nullable=False,
        ),
        # Un mismo MediaRecorder continuo agrupa varios segmentos bajo un
        # mismo recording_id; si el candidato recarga la página se abre uno
        # nuevo (grabaciones discontinuas dentro de la misma sesión).
        sa.Column("recording_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("sequence_number", sa.Integer(), nullable=False),
        sa.Column("object_key", sa.Text(), nullable=False),
        sa.Column("content_type", sa.Text(), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
    )
    op.create_index(
        "ix_proctoring_video_segment_session_id", "proctoring_video_segment", ["session_id"]
    )
    op.create_unique_constraint(
        "uq_proctoring_video_segment_order",
        "proctoring_video_segment",
        ["session_id", "recording_id", "sequence_number"],
    )

    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON proctoring_video_segment TO rhconnect_app")
    op.execute("ALTER TABLE proctoring_video_segment ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE proctoring_video_segment FORCE ROW LEVEL SECURITY")
    op.execute(
        """
        CREATE POLICY proctoring_video_segment_tenant_isolation ON proctoring_video_segment
        USING (
            current_setting('app.bypass_rls', true) = 'on'
            OR tenant_id = NULLIF(current_setting('app.current_tenant', true), '')::uuid
        )
        """
    )


def downgrade() -> None:
    op.drop_table("proctoring_video_segment")
    op.drop_column("proctoring_session", "consolidated_video_keys")
    op.drop_column("proctoring_session", "video_status")
    op.drop_constraint("ck_proctoring_session_subject_xor", "proctoring_session", type_="check")
    op.drop_index("ix_proctoring_session_psychometric_result_id", "proctoring_session")
    op.drop_column("proctoring_session", "psychometric_result_id")
    op.alter_column("proctoring_session", "exam_result_id", nullable=False)
    bind = op.get_bind()
    proctoring_video_status.drop(bind, checkfirst=True)
    # 'voice_detected'/'camera_lost' de proctoring_event_type quedan
    # huérfanos (Postgres no permite quitar valores de un enum).
