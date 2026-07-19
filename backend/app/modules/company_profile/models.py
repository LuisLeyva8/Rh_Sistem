from enum import StrEnum
from typing import Any
from uuid import UUID

from sqlalchemy import Boolean, ForeignKey, Text, text
from sqlalchemy import Enum as SAEnum
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin


class ProfileMode(StrEnum):
    HTML = "html"
    BUILDER = "builder"


class TenantPublicProfile(TimestampMixin, Base):
    """Perfil público de la empresa (`/empresas/{slug}`). Contenido editable
    por el tenant_admin: HTML libre sanitizado o bloques tipo drag-drop
    (`blocks`), a elección del tenant vía `mode`."""

    __tablename__ = "tenant_public_profile"

    tenant_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenant.id", ondelete="CASCADE"), primary_key=True
    )
    is_published: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=text("false")
    )
    # Interruptor maestro: si está apagado, ninguna vacante de este tenant
    # aparece en la bolsa de trabajo pública aunque esté marcada `is_public`.
    accepts_public_applications: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=text("false")
    )
    mode: Mapped[ProfileMode] = mapped_column(
        SAEnum(ProfileMode, name="profile_mode", values_callable=lambda e: [m.value for m in e]),
        default=ProfileMode.BUILDER,
        server_default="builder",
    )
    # Sanitizado server-side (nh3) antes de persistir; ver company_profile/service.py.
    html_content: Mapped[str | None] = mapped_column(Text)
    blocks: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, default=list, server_default=text("'[]'::jsonb")
    )
    updated_by: Mapped[UUID | None] = mapped_column(
        ForeignKey("app_user.id", ondelete="SET NULL")
    )
