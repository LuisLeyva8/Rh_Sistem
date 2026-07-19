"""Landing pública, bolsa de trabajo pública y perfil de empresa

Revision ID: 0023_public_jobs
Revises: 0022_face_verification
Create Date: 2026-07-19

"""
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0023_public_jobs"
down_revision: str | None = "0022_face_verification"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

profile_mode = postgresql.ENUM("html", "builder", name="profile_mode", create_type=False)
job_application_status = postgresql.ENUM(
    "pending", "approved", "rejected", name="job_application_status", create_type=False
)


def upgrade() -> None:
    bind = op.get_bind()

    # --- tenant.slug: URL del perfil público / filtro de la bolsa de trabajo ---
    op.add_column("tenant", sa.Column("slug", sa.Text(), nullable=True))
    op.execute(
        """
        UPDATE tenant
        SET slug = lower(regexp_replace(regexp_replace(name, '[^a-zA-Z0-9]+', '-', 'g'), '^-+|-+$', '', 'g'))
            || '-' || substr(id::text, 1, 8)
        WHERE slug IS NULL
        """
    )
    op.alter_column("tenant", "slug", nullable=False)
    op.create_unique_constraint("uq_tenant_slug", "tenant", ["slug"])

    # --- vacancy: location + is_public ---
    op.add_column("vacancy", sa.Column("location", sa.Text(), nullable=True))
    op.add_column(
        "vacancy",
        sa.Column("is_public", sa.Boolean(), nullable=False, server_default=sa.text("false")),
    )
    op.create_index("ix_vacancy_public_board", "vacancy", ["is_public", "status"])

    # 'public_board' no puede usarse en esta misma transacción/migración (ver
    # 0020/0021/0022); solo se agrega el valor, se usa desde el próximo commit.
    op.execute("ALTER TYPE recruitment_source ADD VALUE IF NOT EXISTS 'public_board'")

    # --- tenant_public_profile ---
    profile_mode.create(bind, checkfirst=True)
    op.create_table(
        "tenant_public_profile",
        sa.Column(
            "tenant_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tenant.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("is_published", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column(
            "accepts_public_applications",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column("mode", profile_mode, nullable=False, server_default="builder"),
        sa.Column("html_content", sa.Text(), nullable=True),
        sa.Column(
            "blocks", postgresql.JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")
        ),
        sa.Column(
            "updated_by",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("app_user.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
    )

    # --- job_application ---
    job_application_status.create(bind, checkfirst=True)
    op.create_table(
        "job_application",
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
        sa.Column("cv_object_key", sa.Text(), nullable=False),
        sa.Column("cv_file_name", sa.Text(), nullable=False),
        sa.Column("cv_content_type", sa.Text(), nullable=False),
        sa.Column("cv_size_bytes", sa.BigInteger(), nullable=False),
        sa.Column(
            "status", job_application_status, nullable=False, server_default="pending"
        ),
        sa.Column("rejection_reason", sa.Text(), nullable=True),
        sa.Column(
            "reviewed_by",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("app_user.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "candidate_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("candidate.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.UniqueConstraint("vacancy_id", "email", name="uq_job_application_vacancy_email"),
    )
    op.create_index(
        "ix_job_application_tenant_status", "job_application", ["tenant_id", "status"]
    )
    op.create_index("ix_job_application_vacancy", "job_application", ["vacancy_id"])

    # --- Permisos rol de aplicación + RLS (mismo patrón que 0002) ---
    tenant_tables = ("tenant_public_profile", "job_application")
    op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON {', '.join(tenant_tables)} TO rhconnect_app")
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
    op.drop_table("job_application")
    op.drop_table("tenant_public_profile")
    bind = op.get_bind()
    job_application_status.drop(bind, checkfirst=True)
    profile_mode.drop(bind, checkfirst=True)
    op.drop_index("ix_vacancy_public_board", table_name="vacancy")
    op.drop_column("vacancy", "is_public")
    op.drop_column("vacancy", "location")
    op.drop_constraint("uq_tenant_slug", "tenant", type_="unique")
    op.drop_column("tenant", "slug")
    # 'public_board' queda huérfano en el enum (Postgres no permite quitar
    # valores), igual que 'face_verification' en 0022.
