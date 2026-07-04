"""Entrevistas y evaluaciones estructuradas

Revision ID: 0006_interviews
Revises: 0005_exams_ai
Create Date: 2026-07-03

"""
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0006_interviews"
down_revision: str | None = "0005_exams_ai"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

interview_kind = postgresql.ENUM("hr", "technical", name="interview_kind", create_type=False)
interview_status = postgresql.ENUM(
    "scheduled", "completed", "cancelled", "no_show", name="interview_status", create_type=False
)
meeting_provider = postgresql.ENUM(
    "google_meet", "teams", "zoom", "other", name="meeting_provider", create_type=False
)
interview_recommendation = postgresql.ENUM(
    "strong_yes",
    "yes",
    "neutral",
    "no",
    "strong_no",
    name="interview_recommendation",
    create_type=False,
)

_ALL_ENUMS = (interview_kind, interview_status, meeting_provider, interview_recommendation)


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

    op.create_table(
        "interview",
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
            "vacancy_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("vacancy.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "interviewer_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("app_user.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "scheduled_by",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("app_user.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("kind", interview_kind, nullable=False),
        sa.Column("status", interview_status, nullable=False, server_default="scheduled"),
        sa.Column("scheduled_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("duration_minutes", sa.Integer(), nullable=False, server_default="60"),
        sa.Column("meeting_provider", meeting_provider, nullable=True),
        sa.Column("meeting_url", sa.Text(), nullable=True),
        sa.Column("location", sa.Text(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        *_timestamps(),
    )
    op.create_index("ix_interview_candidate_id", "interview", ["candidate_id"])
    op.create_index("ix_interview_tenant_candidate", "interview", ["tenant_id", "candidate_id"])
    op.create_index(
        "ix_interview_tenant_interviewer", "interview", ["tenant_id", "interviewer_id"]
    )

    op.create_table(
        "interview_evaluation",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "tenant_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tenant.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "interview_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("interview.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "evaluator_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("app_user.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("scores", postgresql.JSONB(), nullable=False),
        sa.Column("overall_score", sa.Numeric(5, 2), nullable=False),
        sa.Column("recommendation", interview_recommendation, nullable=False),
        sa.Column("strengths", sa.Text(), nullable=True),
        sa.Column("weaknesses", sa.Text(), nullable=True),
        sa.Column("comments", sa.Text(), nullable=True),
        *_timestamps(),
        sa.UniqueConstraint(
            "interview_id", "evaluator_id", name="uq_interview_evaluation_evaluator"
        ),
    )
    op.create_index(
        "ix_interview_evaluation_interview_id", "interview_evaluation", ["interview_id"]
    )
    op.create_index(
        "ix_interview_evaluation_tenant_interview",
        "interview_evaluation",
        ["tenant_id", "interview_id"],
    )

    # --- Permisos rol de aplicación + RLS ---
    tables = ("interview", "interview_evaluation")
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
    op.drop_table("interview_evaluation")
    op.drop_table("interview")
    bind = op.get_bind()
    for enum_type in _ALL_ENUMS:
        enum_type.drop(bind, checkfirst=True)
