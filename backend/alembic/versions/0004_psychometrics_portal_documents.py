"""Biblioteca psicométrica, acceso candidato por enlace mágico y documentos

Revision ID: 0004_psychometrics
Revises: 0003_workflows_rules
Create Date: 2026-07-03

"""
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0004_psychometrics"
down_revision: str | None = "0003_workflows_rules"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

psychometric_result_status = postgresql.ENUM(
    "pending", "completed", "cancelled", name="psychometric_result_status", create_type=False
)
token_purpose = postgresql.ENUM(
    "psychometric_test", name="token_purpose", create_type=False
)
document_type = postgresql.ENUM(
    "cv",
    "identification",
    "proof_of_address",
    "certificate",
    "other",
    name="document_type",
    create_type=False,
)

_ALL_ENUMS = (psychometric_result_status, token_purpose, document_type)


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

    # Nueva causa de transición: acción del propio candidato (PG 12+ permite
    # ADD VALUE en transacción mientras no se use en la misma).
    op.execute("ALTER TYPE state_trigger ADD VALUE IF NOT EXISTS 'candidate'")

    op.create_table(
        "psychometric_test",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        # NULL = prueba global de la plataforma; con valor = del tenant.
        sa.Column(
            "tenant_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tenant.id", ondelete="RESTRICT"),
            nullable=True,
        ),
        sa.Column(
            "created_by",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("app_user.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("instructions", sa.Text(), nullable=True),
        sa.Column("time_limit_minutes", sa.Integer(), nullable=True),
        sa.Column("questions", postgresql.JSONB(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
        *_timestamps(),
    )
    op.create_index(
        "ix_psychometric_test_tenant_active", "psychometric_test", ["tenant_id", "is_active"]
    )

    op.create_table(
        "psychometric_result",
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
            "test_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("psychometric_test.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "assigned_by",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("app_user.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("test_name", sa.Text(), nullable=False),
        sa.Column("instructions", sa.Text(), nullable=True),
        sa.Column("time_limit_minutes", sa.Integer(), nullable=True),
        sa.Column("questions_snapshot", postgresql.JSONB(), nullable=False),
        sa.Column(
            "status", psychometric_result_status, nullable=False, server_default="pending"
        ),
        sa.Column("answers", postgresql.JSONB(), nullable=True),
        sa.Column("score", sa.Numeric(5, 2), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        *_timestamps(),
    )
    op.create_index(
        "ix_psychometric_result_candidate_id", "psychometric_result", ["candidate_id"]
    )
    op.create_index(
        "ix_psychometric_result_tenant_candidate",
        "psychometric_result",
        ["tenant_id", "candidate_id"],
    )

    op.create_table(
        "candidate_access_token",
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
            "created_by",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("app_user.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("purpose", token_purpose, nullable=False),
        sa.Column("resource_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("token_hash", sa.Text(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.UniqueConstraint("token_hash", name="uq_candidate_access_token_hash"),
    )
    op.create_index(
        "ix_candidate_access_token_candidate_id", "candidate_access_token", ["candidate_id"]
    )

    op.create_table(
        "document",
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
            "uploaded_by",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("app_user.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("doc_type", document_type, nullable=False),
        sa.Column("file_name", sa.Text(), nullable=False),
        sa.Column("content_type", sa.Text(), nullable=False),
        sa.Column("size_bytes", sa.BigInteger(), nullable=False),
        sa.Column("object_key", sa.Text(), nullable=False),
        *_timestamps(),
        sa.UniqueConstraint("object_key", name="uq_document_object_key"),
    )
    op.create_index("ix_document_candidate_id", "document", ["candidate_id"])

    # --- Permisos rol de aplicación + RLS ---
    standard_tables = ("psychometric_result", "candidate_access_token", "document")
    op.execute(
        "GRANT SELECT, INSERT, UPDATE, DELETE ON psychometric_test, "
        f"{', '.join(standard_tables)} TO rhconnect_app"
    )
    for table in standard_tables:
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

    # psychometric_test: las globales (tenant_id NULL) se LEEN desde
    # cualquier tenant, pero solo la plataforma (bypass) las escribe.
    op.execute("ALTER TABLE psychometric_test ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE psychometric_test FORCE ROW LEVEL SECURITY")
    op.execute(
        """
        CREATE POLICY psychometric_test_read ON psychometric_test
        FOR SELECT
        USING (
            current_setting('app.bypass_rls', true) = 'on'
            OR tenant_id IS NULL
            OR tenant_id = NULLIF(current_setting('app.current_tenant', true), '')::uuid
        )
        """
    )
    op.execute(
        """
        CREATE POLICY psychometric_test_insert ON psychometric_test
        FOR INSERT
        WITH CHECK (
            current_setting('app.bypass_rls', true) = 'on'
            OR tenant_id = NULLIF(current_setting('app.current_tenant', true), '')::uuid
        )
        """
    )
    op.execute(
        """
        CREATE POLICY psychometric_test_update ON psychometric_test
        FOR UPDATE
        USING (
            current_setting('app.bypass_rls', true) = 'on'
            OR tenant_id = NULLIF(current_setting('app.current_tenant', true), '')::uuid
        )
        """
    )
    op.execute(
        """
        CREATE POLICY psychometric_test_delete ON psychometric_test
        FOR DELETE
        USING (
            current_setting('app.bypass_rls', true) = 'on'
            OR tenant_id = NULLIF(current_setting('app.current_tenant', true), '')::uuid
        )
        """
    )


def downgrade() -> None:
    op.drop_table("document")
    op.drop_table("candidate_access_token")
    op.drop_table("psychometric_result")
    op.drop_table("psychometric_test")
    bind = op.get_bind()
    for enum_type in _ALL_ENUMS:
        enum_type.drop(bind, checkfirst=True)
    # El valor 'candidate' de state_trigger no se puede quitar de un enum
    # PostgreSQL; queda inofensivo en downgrade.
