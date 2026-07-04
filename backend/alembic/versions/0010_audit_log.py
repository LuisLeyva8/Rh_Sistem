"""Bitácora de auditoría append-only (hardening, Fase 11)

Revision ID: 0010_audit_log
Revises: 0009_proctoring
Create Date: 2026-07-04

"""
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0010_audit_log"
down_revision: str | None = "0009_proctoring"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

audit_actor_type = postgresql.ENUM(
    "user", "candidate", "anonymous", name="audit_actor_type", create_type=False
)


def upgrade() -> None:
    audit_actor_type.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "audit_log",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        # Sin FK a tenant: la bitácora sobrevive a cualquier limpieza y las
        # operaciones de plataforma (super_admin) quedan con tenant NULL.
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("actor_type", audit_actor_type, nullable=False),
        sa.Column("actor_id", sa.Text(), nullable=True),
        sa.Column("actor_email", sa.Text(), nullable=True),
        sa.Column("method", sa.Text(), nullable=False),
        sa.Column("path", sa.Text(), nullable=False),
        sa.Column("status_code", sa.Integer(), nullable=False),
        sa.Column("ip", sa.Text(), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
    )
    op.create_index("ix_audit_log_tenant_created", "audit_log", ["tenant_id", "created_at"])

    # Append-only: el rol de la app solo puede leer e insertar (sin UPDATE ni
    # DELETE); además la política INSERT exige bypass — solo escribe el
    # middleware de auditoría, nunca una sesión tenant.
    op.execute("GRANT SELECT, INSERT ON audit_log TO rhconnect_app")
    op.execute("ALTER TABLE audit_log ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE audit_log FORCE ROW LEVEL SECURITY")
    op.execute(
        """
        CREATE POLICY audit_log_select ON audit_log FOR SELECT
        USING (
            current_setting('app.bypass_rls', true) = 'on'
            OR tenant_id = NULLIF(current_setting('app.current_tenant', true), '')::uuid
        )
        """
    )
    op.execute(
        """
        CREATE POLICY audit_log_insert ON audit_log FOR INSERT
        WITH CHECK (current_setting('app.bypass_rls', true) = 'on')
        """
    )


def downgrade() -> None:
    op.drop_table("audit_log")
    audit_actor_type.drop(op.get_bind(), checkfirst=True)
