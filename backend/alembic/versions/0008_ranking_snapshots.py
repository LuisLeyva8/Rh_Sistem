"""Snapshots de ranking ponderado + operación IA ranking_explanation

Revision ID: 0008_ranking
Revises: 0007_messaging
Create Date: 2026-07-03

"""
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0008_ranking"
down_revision: str | None = "0007_messaging"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("ALTER TYPE ai_operation ADD VALUE IF NOT EXISTS 'ranking_explanation'")

    op.create_table(
        "candidate_ranking_snapshot",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("snapshot_id", postgresql.UUID(as_uuid=True), nullable=False),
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
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("total_score", sa.Numeric(5, 2), nullable=True),
        sa.Column("components", postgresql.JSONB(), nullable=False),
        sa.Column("weights", postgresql.JSONB(), nullable=False),
        sa.Column("ai_explanation", sa.Text(), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
    )
    op.create_index(
        "ix_candidate_ranking_snapshot_snapshot_id", "candidate_ranking_snapshot", ["snapshot_id"]
    )
    op.create_index(
        "ix_ranking_snapshot_tenant_vacancy_snapshot",
        "candidate_ranking_snapshot",
        ["tenant_id", "vacancy_id", "snapshot_id"],
    )

    op.execute(
        "GRANT SELECT, INSERT, UPDATE, DELETE ON candidate_ranking_snapshot TO rhconnect_app"
    )
    op.execute("ALTER TABLE candidate_ranking_snapshot ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE candidate_ranking_snapshot FORCE ROW LEVEL SECURITY")
    op.execute(
        """
        CREATE POLICY candidate_ranking_snapshot_tenant_isolation ON candidate_ranking_snapshot
        USING (
            current_setting('app.bypass_rls', true) = 'on'
            OR tenant_id = NULLIF(current_setting('app.current_tenant', true), '')::uuid
        )
        """
    )


def downgrade() -> None:
    op.drop_table("candidate_ranking_snapshot")
    # El valor 'ranking_explanation' de ai_operation no se puede quitar de
    # un enum PostgreSQL; queda inofensivo en downgrade.
