"""Proctoring (sesiones + eventos + índice de integridad) y OCR de exámenes

Revision ID: 0009_proctoring
Revises: 0008_ranking
Create Date: 2026-07-03

"""
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0009_proctoring"
down_revision: str | None = "0008_ranking"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

proctoring_session_status = postgresql.ENUM(
    "active", "completed", name="proctoring_session_status", create_type=False
)
proctoring_event_type = postgresql.ENUM(
    "tab_switch",
    "window_blur",
    "fullscreen_exit",
    "face_missing",
    "multiple_faces",
    "forbidden_device",
    "paste",
    "other",
    name="proctoring_event_type",
    create_type=False,
)
proctoring_severity = postgresql.ENUM(
    "low", "medium", "high", name="proctoring_severity", create_type=False
)

_ALL_ENUMS = (proctoring_session_status, proctoring_event_type, proctoring_severity)


def upgrade() -> None:
    bind = op.get_bind()
    for enum_type in _ALL_ENUMS:
        enum_type.create(bind, checkfirst=True)

    op.execute("ALTER TYPE ai_operation ADD VALUE IF NOT EXISTS 'exam_ocr'")

    # Examen aplicado en papel: escaneo en el bucket proctoring-evidence.
    op.add_column("exam_result", sa.Column("scan_object_key", sa.Text(), nullable=True))

    op.create_table(
        "proctoring_session",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "tenant_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tenant.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "candidate_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("candidate.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "exam_result_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("exam_result.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "status", proctoring_session_status, nullable=False, server_default="active"
        ),
        sa.Column(
            "started_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("integrity_score", sa.Numeric(5, 2), nullable=True),
    )
    op.create_index(
        "ix_proctoring_session_candidate_id", "proctoring_session", ["candidate_id"]
    )
    op.create_index(
        "ix_proctoring_session_exam_result_id", "proctoring_session", ["exam_result_id"]
    )
    op.create_index(
        "ix_proctoring_session_tenant_candidate",
        "proctoring_session",
        ["tenant_id", "candidate_id"],
    )

    op.create_table(
        "proctoring_event",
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
        sa.Column("event_type", proctoring_event_type, nullable=False),
        sa.Column("severity", proctoring_severity, nullable=False),
        sa.Column(
            "occurred_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column("evidence_object_key", sa.Text(), nullable=True),
        sa.Column("details", postgresql.JSONB(), nullable=True),
    )
    op.create_index("ix_proctoring_event_session_id", "proctoring_event", ["session_id"])

    # --- Permisos rol de aplicación + RLS ---
    tables = ("proctoring_session", "proctoring_event")
    op.execute(
        f"GRANT SELECT, INSERT, UPDATE, DELETE ON {', '.join(tables)} TO rhconnect_app"
    )
    for table in tables:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(
            f"""
            CREATE POLICY {table}_tenant_isolation ON {table}
            USING (
                current_setting('app.bypass_rls', true) = 'on'
                OR tenant_id = NULLIF(current_setting('app.current_tenant', true), '')::uuid
            )
            """
        )


def downgrade() -> None:
    op.drop_table("proctoring_event")
    op.drop_table("proctoring_session")
    op.drop_column("exam_result", "scan_object_key")
    bind = op.get_bind()
    for enum_type in _ALL_ENUMS:
        enum_type.drop(bind, checkfirst=True)
    # El valor 'exam_ocr' de ai_operation queda inofensivo en downgrade.
