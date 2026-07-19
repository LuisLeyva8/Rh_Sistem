"""Verificación de correo antes de activar un usuario

Revision ID: 0020_email_verification
Revises: 0019_tenant_nav_colors
Create Date: 2026-07-18

"""
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0020_email_verification"
down_revision: str | None = "0019_tenant_nav_colors"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # No se puede usar el valor nuevo en la misma transacción en que se
    # agrega; esta migración solo lo agrega, cualquier INSERT que lo use
    # corre después (fuera de esta migración).
    op.execute("ALTER TYPE user_status ADD VALUE IF NOT EXISTS 'pending_verification'")

    op.create_table(
        "user_email_verification_token",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "tenant_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tenant.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("app_user.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("token_hash", sa.Text(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.UniqueConstraint("token_hash", name="uq_user_email_verification_token_hash"),
    )
    op.create_index(
        "ix_user_email_verification_token_user_id",
        "user_email_verification_token",
        ["user_id"],
    )

    op.execute(
        "GRANT SELECT, INSERT, UPDATE, DELETE ON user_email_verification_token TO rhconnect_app"
    )
    op.execute("ALTER TABLE user_email_verification_token ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE user_email_verification_token FORCE ROW LEVEL SECURITY")
    op.execute(
        """
        CREATE POLICY user_email_verification_token_tenant_isolation
        ON user_email_verification_token
        USING (
            current_setting('app.bypass_rls', true) = 'on'
            OR tenant_id = NULLIF(current_setting('app.current_tenant', true), '')::uuid
        )
        """
    )


def downgrade() -> None:
    op.drop_table("user_email_verification_token")
    # No se puede quitar un valor de un enum en Postgres sin recrear el tipo;
    # se deja el valor 'pending_verification' huérfano en downgrade.
