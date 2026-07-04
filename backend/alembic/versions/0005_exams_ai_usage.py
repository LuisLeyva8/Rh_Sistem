"""Exámenes técnicos generados por IA y métricas de consumo de IA por tenant

Revision ID: 0005_exams_ai
Revises: 0004_psychometrics
Create Date: 2026-07-03

"""
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0005_exams_ai"
down_revision: str | None = "0004_psychometrics"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

technical_exam_status = postgresql.ENUM(
    "generating", "ready", "failed", "archived", name="technical_exam_status", create_type=False
)
exam_result_status = postgresql.ENUM(
    "pending", "submitted", "graded", "cancelled", name="exam_result_status", create_type=False
)
ai_operation = postgresql.ENUM(
    "cv_analysis", "exam_generation", "exam_grading", name="ai_operation", create_type=False
)

_ALL_ENUMS = (technical_exam_status, exam_result_status, ai_operation)


def _timestamps() -> list[sa.Column]:
    return [
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
    ]


def upgrade() -> None:
    bind = op.get_bind()
    for enum_type in _ALL_ENUMS:
        enum_type.create(bind, checkfirst=True)

    # Nuevo propósito de enlace mágico: aplicar el examen técnico.
    op.execute("ALTER TYPE token_purpose ADD VALUE IF NOT EXISTS 'technical_exam'")

    op.create_table(
        "technical_exam",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "tenant_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tenant.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "vacancy_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("vacancy.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "created_by",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("app_user.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("question_count", sa.Integer(), nullable=False),
        sa.Column("time_limit_minutes", sa.Integer(), nullable=True),
        sa.Column("status", technical_exam_status, nullable=False, server_default="generating"),
        sa.Column("questions", postgresql.JSONB(), nullable=True),
        sa.Column("generation_model", sa.Text(), nullable=True),
        sa.Column("generation_prompt_version", sa.Text(), nullable=True),
        sa.Column("generation_error", sa.Text(), nullable=True),
        *_timestamps(),
    )
    op.create_index(
        "ix_technical_exam_tenant_vacancy", "technical_exam", ["tenant_id", "vacancy_id"]
    )

    op.create_table(
        "exam_result",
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
            "exam_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("technical_exam.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "assigned_by",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("app_user.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("exam_title", sa.Text(), nullable=False),
        sa.Column("time_limit_minutes", sa.Integer(), nullable=True),
        sa.Column("questions_snapshot", postgresql.JSONB(), nullable=False),
        sa.Column("status", exam_result_status, nullable=False, server_default="pending"),
        sa.Column("answers", postgresql.JSONB(), nullable=True),
        sa.Column("score", sa.Numeric(5, 2), nullable=True),
        sa.Column("grading_detail", postgresql.JSONB(), nullable=True),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("graded_at", sa.DateTime(timezone=True), nullable=True),
        *_timestamps(),
    )
    op.create_index("ix_exam_result_candidate_id", "exam_result", ["candidate_id"])
    op.create_index(
        "ix_exam_result_tenant_candidate", "exam_result", ["tenant_id", "candidate_id"]
    )

    op.create_table(
        "tenant_usage_metric",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "tenant_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tenant.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("operation", ai_operation, nullable=False),
        sa.Column("model", sa.Text(), nullable=False),
        sa.Column("prompt_version", sa.Text(), nullable=False),
        sa.Column("input_tokens", sa.BigInteger(), nullable=False),
        sa.Column("output_tokens", sa.BigInteger(), nullable=False),
        sa.Column("resource_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
    )
    op.create_index(
        "ix_tenant_usage_metric_tenant_operation",
        "tenant_usage_metric",
        ["tenant_id", "operation"],
    )

    # --- Permisos rol de aplicación + RLS ---
    tables = ("technical_exam", "exam_result", "tenant_usage_metric")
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
    op.drop_table("tenant_usage_metric")
    op.drop_table("exam_result")
    op.drop_table("technical_exam")
    bind = op.get_bind()
    for enum_type in _ALL_ENUMS:
        enum_type.drop(bind, checkfirst=True)
    # El valor 'technical_exam' de token_purpose no se puede quitar de un
    # enum PostgreSQL; queda inofensivo en downgrade.
