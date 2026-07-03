"""Vacantes, candidatos, historial de estados y notas + RLS

Revision ID: 0002_vacancies_candidates
Revises: 0001_tenants_users
Create Date: 2026-07-03

"""
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0002_vacancies_candidates"
down_revision: str | None = "0001_tenants_users"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Tipos enum creados explícitamente (algunos se usan en varias columnas/tablas;
# create_type=False evita CREATE TYPE duplicado dentro de create_table).
contract_type = postgresql.ENUM(
    "permanent", "temporary", "project", "internship", name="contract_type", create_type=False
)
work_mode = postgresql.ENUM("onsite", "remote", "hybrid", name="work_mode", create_type=False)
seniority = postgresql.ENUM("junior", "mid", "senior", "lead", name="seniority", create_type=False)
recruitment_source = postgresql.ENUM(
    "indeed",
    "occ",
    "computrabajo",
    "linkedin",
    "internal",
    "facebook",
    "manual",
    name="recruitment_source",
    create_type=False,
)
vacancy_status = postgresql.ENUM(
    "draft", "open", "paused", "closed", "cancelled", name="vacancy_status", create_type=False
)
candidate_state = postgresql.ENUM(
    "new",
    "invited",
    "psychometric_pending",
    "psychometric_done",
    "technical_exam",
    "hr_interview",
    "technical_interview",
    "job_offer",
    "hired",
    "rejected",
    name="candidate_state",
    create_type=False,
)
state_trigger = postgresql.ENUM(
    "manual", "workflow", "rule", name="state_trigger", create_type=False
)

_ALL_ENUMS = (
    contract_type,
    work_mode,
    seniority,
    recruitment_source,
    vacancy_status,
    candidate_state,
    state_trigger,
)


def upgrade() -> None:
    bind = op.get_bind()
    for enum_type in _ALL_ENUMS:
        enum_type.create(bind, checkfirst=True)

    op.create_table(
        "vacancy",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "tenant_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tenant.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "created_by",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("app_user.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "assigned_recruiter_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("app_user.id", ondelete="RESTRICT"),
            nullable=True,
        ),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("area", sa.Text(), nullable=True),
        sa.Column("department", sa.Text(), nullable=True),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("requirements", sa.Text(), nullable=True),
        sa.Column("salary_min", sa.Numeric(12, 2), nullable=True),
        sa.Column("salary_max", sa.Numeric(12, 2), nullable=True),
        sa.Column("currency", sa.String(3), nullable=False, server_default="MXN"),
        sa.Column("contract_type", contract_type, nullable=False),
        sa.Column("work_mode", work_mode, nullable=False),
        sa.Column("seniority", seniority, nullable=False),
        sa.Column(
            "competencies",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column(
            "technologies",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column("positions_count", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("source", recruitment_source, nullable=False, server_default="manual"),
        sa.Column("status", vacancy_status, nullable=False, server_default="draft"),
        sa.Column("opens_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("closes_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.CheckConstraint(
            "salary_max IS NULL OR salary_min IS NULL OR salary_max >= salary_min",
            name="ck_vacancy_salary_range",
        ),
        sa.CheckConstraint("positions_count > 0", name="ck_vacancy_positions_positive"),
    )
    op.create_index("ix_vacancy_tenant_id", "vacancy", ["tenant_id"])
    op.create_index("ix_vacancy_tenant_status", "vacancy", ["tenant_id", "status"])

    op.create_table(
        "candidate",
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
            sa.ForeignKey("vacancy.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("full_name", sa.Text(), nullable=False),
        sa.Column("email", sa.Text(), nullable=False),
        sa.Column("phone", sa.Text(), nullable=True),
        sa.Column("whatsapp", sa.Text(), nullable=True),
        sa.Column("photo_url", sa.Text(), nullable=True),
        sa.Column("state", candidate_state, nullable=False, server_default="new"),
        sa.Column(
            "state_updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column("source", recruitment_source, nullable=False, server_default="manual"),
        sa.Column("ai_summary", postgresql.JSONB(), nullable=True),
        sa.Column("ai_match_score", sa.Numeric(5, 2), nullable=True),
        sa.Column("ai_match_explanation", sa.Text(), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.UniqueConstraint("vacancy_id", "email", name="uq_candidate_vacancy_email"),
    )
    op.create_index("ix_candidate_tenant_state", "candidate", ["tenant_id", "state"])
    op.create_index("ix_candidate_tenant_vacancy", "candidate", ["tenant_id", "vacancy_id"])

    op.create_table(
        "candidate_state_history",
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
        sa.Column("from_state", candidate_state, nullable=True),
        sa.Column("to_state", candidate_state, nullable=False),
        sa.Column(
            "changed_by",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("app_user.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("trigger", state_trigger, nullable=False, server_default="manual"),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
    )
    op.create_index(
        "ix_candidate_state_history_candidate_id", "candidate_state_history", ["candidate_id"]
    )

    op.create_table(
        "candidate_note",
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
            "author_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("app_user.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
    )
    op.create_index("ix_candidate_note_candidate_id", "candidate_note", ["candidate_id"])

    # --- Permisos rol de aplicación + RLS ---
    tenant_tables = ("vacancy", "candidate", "candidate_state_history", "candidate_note")
    op.execute(
        f"GRANT SELECT, INSERT, UPDATE, DELETE ON {', '.join(tenant_tables)} TO rhconnect_app"
    )
    for table in tenant_tables:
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
    op.drop_table("candidate_note")
    op.drop_table("candidate_state_history")
    op.drop_table("candidate")
    op.drop_table("vacancy")
    bind = op.get_bind()
    for enum_type in _ALL_ENUMS:
        enum_type.drop(bind, checkfirst=True)
