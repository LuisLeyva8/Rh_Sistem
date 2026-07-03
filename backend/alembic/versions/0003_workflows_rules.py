"""Motor de workflow por bloques + motor de reglas + RLS

Revision ID: 0003_workflows_rules
Revises: 0002_vacancies_candidates
Create Date: 2026-07-03

"""
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0003_workflows_rules"
down_revision: str | None = "0002_vacancies_candidates"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

workflow_template_status = postgresql.ENUM(
    "draft", "published", "archived", name="workflow_template_status", create_type=False
)
workflow_block_type = postgresql.ENUM(
    "cv_reception",
    "ai_analysis",
    "send_message",
    "psychometric_test",
    "technical_exam",
    "interview",
    "document_request",
    "evaluation_capture",
    "reference_check",
    "job_offer",
    "hiring",
    "rejection",
    name="workflow_block_type",
    create_type=False,
)
execution_mode = postgresql.ENUM(
    "automatic", "manual", name="execution_mode", create_type=False
)
workflow_instance_status = postgresql.ENUM(
    "active", "completed", "cancelled", name="workflow_instance_status", create_type=False
)
workflow_step_status = postgresql.ENUM(
    "pending", "active", "completed", "skipped", name="workflow_step_status", create_type=False
)
rule_event_type = postgresql.ENUM(
    "state_changed", "schedule", name="rule_event_type", create_type=False
)
rule_outcome = postgresql.ENUM(
    "success", "skipped", "error", name="rule_outcome", create_type=False
)

_ALL_ENUMS = (
    workflow_template_status,
    workflow_block_type,
    execution_mode,
    workflow_instance_status,
    workflow_step_status,
    rule_event_type,
    rule_outcome,
)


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
        "workflow_template",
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
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("status", workflow_template_status, nullable=False, server_default="draft"),
        *_timestamps(),
        sa.UniqueConstraint(
            "tenant_id", "name", "version", name="uq_workflow_template_name_version"
        ),
    )
    op.create_index(
        "ix_workflow_template_tenant_status", "workflow_template", ["tenant_id", "status"]
    )

    op.create_table(
        "workflow_template_block",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "tenant_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tenant.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "template_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("workflow_template.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("block_type", workflow_block_type, nullable=False),
        sa.Column("execution_mode", execution_mode, nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column(
            "config", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")
        ),
        *_timestamps(),
        sa.UniqueConstraint("template_id", "position", name="uq_workflow_block_position"),
    )
    op.create_index(
        "ix_workflow_template_block_template_id", "workflow_template_block", ["template_id"]
    )

    op.create_table(
        "workflow_instance",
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
            "template_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("workflow_template.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("template_name", sa.Text(), nullable=False),
        sa.Column("template_version", sa.Integer(), nullable=False),
        sa.Column("snapshot", postgresql.JSONB(), nullable=False),
        sa.Column("status", workflow_instance_status, nullable=False, server_default="active"),
        sa.Column("current_position", sa.Integer(), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        *_timestamps(),
        sa.UniqueConstraint("candidate_id", name="uq_workflow_instance_candidate"),
    )
    op.create_index(
        "ix_workflow_instance_tenant_status", "workflow_instance", ["tenant_id", "status"]
    )

    op.create_table(
        "workflow_instance_step",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "tenant_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tenant.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "instance_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("workflow_instance.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("block_type", workflow_block_type, nullable=False),
        sa.Column("execution_mode", execution_mode, nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column(
            "config", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")
        ),
        sa.Column("status", workflow_step_status, nullable=False, server_default="pending"),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "completed_by",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("app_user.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("comment", sa.Text(), nullable=True),
        *_timestamps(),
        sa.UniqueConstraint("instance_id", "position", name="uq_workflow_step_position"),
    )
    op.create_index(
        "ix_workflow_instance_step_instance_id", "workflow_instance_step", ["instance_id"]
    )

    op.create_table(
        "rule",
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
            nullable=True,
        ),
        sa.Column(
            "created_by",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("app_user.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("event_type", rule_event_type, nullable=False),
        sa.Column("condition", postgresql.JSONB(), nullable=False),
        sa.Column("action", postgresql.JSONB(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
        *_timestamps(),
    )
    op.create_index("ix_rule_tenant_event", "rule", ["tenant_id", "event_type"])

    op.create_table(
        "rule_execution_log",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "tenant_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tenant.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "rule_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("rule.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "candidate_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("candidate.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("outcome", rule_outcome, nullable=False),
        sa.Column("detail", sa.Text(), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
    )
    op.create_index(
        "ix_rule_execution_log_rule_candidate", "rule_execution_log", ["rule_id", "candidate_id"]
    )

    # Plantilla de workflow asignada a la vacante.
    op.add_column(
        "vacancy",
        sa.Column("workflow_template_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.create_foreign_key(
        "fk_vacancy_workflow_template",
        "vacancy",
        "workflow_template",
        ["workflow_template_id"],
        ["id"],
        ondelete="SET NULL",
    )

    # --- Permisos rol de aplicación + RLS ---
    tenant_tables = (
        "workflow_template",
        "workflow_template_block",
        "workflow_instance",
        "workflow_instance_step",
        "rule",
        "rule_execution_log",
    )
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
    op.drop_constraint("fk_vacancy_workflow_template", "vacancy", type_="foreignkey")
    op.drop_column("vacancy", "workflow_template_id")
    op.drop_table("rule_execution_log")
    op.drop_table("rule")
    op.drop_table("workflow_instance_step")
    op.drop_table("workflow_instance")
    op.drop_table("workflow_template_block")
    op.drop_table("workflow_template")
    bind = op.get_bind()
    for enum_type in _ALL_ENUMS:
        enum_type.drop(bind, checkfirst=True)
