"""Permite borrado de audit_log para el job de retención (Fase 11)

Revision ID: 0014_audit_log_retention
Revises: 0013_branding_email_design
Create Date: 2026-07-07

"""
from collections.abc import Sequence

from alembic import op

revision: str = "0014_audit_log_retention"
down_revision: str | None = "0013_branding_email_design"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # La tabla era append-only (solo SELECT/INSERT); el job de retención del
    # worker necesita borrar filas vencidas. Restringido a bypass_rls: una
    # sesión de tenant normal nunca puede borrar, solo el job con
    # app.bypass_rls=on.
    op.execute("GRANT DELETE ON audit_log TO rhconnect_app")
    op.execute(
        """
        CREATE POLICY audit_log_delete ON audit_log FOR DELETE
        USING (current_setting('app.bypass_rls', true) = 'on')
        """
    )


def downgrade() -> None:
    op.execute("DROP POLICY IF EXISTS audit_log_delete ON audit_log")
    op.execute("REVOKE DELETE ON audit_log FROM rhconnect_app")
