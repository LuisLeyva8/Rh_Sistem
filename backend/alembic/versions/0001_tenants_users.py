"""Tenants, planes y usuarios + Row Level Security

Revision ID: 0001_tenants_users
Revises:
Create Date: 2026-07-03

"""
import os
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0001_tenants_users"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

tenant_status = sa.Enum(
    "active", "suspended", "blocked_payment", "cancelled", name="tenant_status"
)
user_role = sa.Enum("super_admin", "tenant_admin", "rh", "interviewer", name="user_role")
user_status = sa.Enum("active", "inactive", name="user_status")


def upgrade() -> None:
    op.create_table(
        "subscription_plan",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.Text(), nullable=False, unique=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column(
            "limits", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")
        ),
        sa.Column("price_monthly", sa.Numeric(10, 2), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
    )

    op.create_table(
        "tenant",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.Text(), nullable=False, unique=True),
        sa.Column("legal_name", sa.Text(), nullable=True),
        sa.Column("logo_url", sa.Text(), nullable=True),
        sa.Column(
            "plan_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("subscription_plan.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("status", tenant_status, nullable=False, server_default="active"),
        sa.Column("subscription_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "settings", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")
        ),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
    )

    op.create_table(
        "app_user",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("keycloak_sub", postgresql.UUID(as_uuid=True), nullable=True, unique=True),
        sa.Column(
            "tenant_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tenant.id", ondelete="RESTRICT"),
            nullable=True,
        ),
        sa.Column("email", sa.Text(), nullable=False, unique=True),
        sa.Column("full_name", sa.Text(), nullable=False),
        sa.Column("phone", sa.Text(), nullable=True),
        sa.Column("role", user_role, nullable=False),
        sa.Column("status", user_status, nullable=False, server_default="active"),
        sa.Column("permissions", postgresql.JSONB(), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.CheckConstraint(
            "(role = 'super_admin') = (tenant_id IS NULL)",
            name="ck_app_user_super_admin_no_tenant",
        ),
    )
    op.create_index("ix_app_user_tenant_id", "app_user", ["tenant_id"])

    # --- Rol de aplicación (sin superusuario, sujeto a RLS) ---
    # En dev el role lo crea infra/postgres/init/01-init.sh (solo corre en el
    # primer initdb de docker). Postgres administrados (Railway, RDS...) no
    # ejecutan ese script, así que la migración lo crea si falta.
    app_role_password = os.environ.get("RHCONNECT_APP_DB_PASSWORD", "rhconnect_app").replace("'", "''")
    op.execute(
        f"""
        DO $$
        DECLARE
            db_name text := current_database();
        BEGIN
            IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'rhconnect_app') THEN
                CREATE ROLE rhconnect_app LOGIN PASSWORD '{app_role_password}'
                    NOSUPERUSER NOCREATEDB NOCREATEROLE;
            END IF;
            EXECUTE format('GRANT CONNECT ON DATABASE %I TO rhconnect_app', db_name);
        END
        $$;
        """
    )
    op.execute("GRANT USAGE ON SCHEMA public TO rhconnect_app")
    op.execute(
        "GRANT SELECT, INSERT, UPDATE, DELETE ON subscription_plan, tenant, app_user "
        "TO rhconnect_app"
    )

    # --- Row Level Security: segunda capa de aislamiento multi-tenant ---
    # El request fija app.current_tenant (o app.bypass_rls para super_admin)
    # como GUC transaction-local; las políticas lo evalúan por fila.
    op.execute("ALTER TABLE app_user ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE app_user FORCE ROW LEVEL SECURITY")
    op.execute(
        """
        CREATE POLICY app_user_tenant_isolation ON app_user
        USING (
            current_setting('app.bypass_rls', true) = 'on'
            OR (
                tenant_id IS NOT NULL
                AND tenant_id = NULLIF(current_setting('app.current_tenant', true), '')::uuid
            )
        )
        """
    )

    op.execute("ALTER TABLE tenant ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE tenant FORCE ROW LEVEL SECURITY")
    op.execute(
        """
        CREATE POLICY tenant_self_access ON tenant
        USING (
            current_setting('app.bypass_rls', true) = 'on'
            OR id = NULLIF(current_setting('app.current_tenant', true), '')::uuid
        )
        """
    )


def downgrade() -> None:
    op.drop_table("app_user")
    op.drop_table("tenant")
    op.drop_table("subscription_plan")
    user_status.drop(op.get_bind())
    user_role.drop(op.get_bind())
    tenant_status.drop(op.get_bind())
