from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, Numeric, Text, text, true
from sqlalchemy import Enum as SAEnum
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin


class TenantStatus(StrEnum):
    ACTIVE = "active"
    SUSPENDED = "suspended"
    BLOCKED_PAYMENT = "blocked_payment"
    CANCELLED = "cancelled"


class TenantThemeStyle(StrEnum):
    MINIMALISM = "minimalism"
    NEUMORPHISM = "neumorphism"
    SKEUOMORPHISM = "skeuomorphism"
    AURORA = "aurora"
    ILLUSTRATIVE = "illustrative"
    GLASSMORPHISM = "glassmorphism"
    CLAYMORPHISM = "claymorphism"
    LIQUID_GLASS = "liquid_glass"


class TenantTextSize(StrEnum):
    SMALL = "small"
    MEDIUM = "medium"
    LARGE = "large"


class SubscriptionPlan(TimestampMixin, Base):
    __tablename__ = "subscription_plan"

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(Text, unique=True)
    description: Mapped[str | None] = mapped_column(Text)
    # Límites del plan: max_users, max_vacancies, ai_tokens_month, storage_gb...
    limits: Mapped[dict[str, Any]] = mapped_column(
        JSONB, default=dict, server_default=text("'{}'::jsonb")
    )
    price_monthly: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    is_active: Mapped[bool] = mapped_column(default=True, server_default=true())


class Tenant(TimestampMixin, Base):
    __tablename__ = "tenant"

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(Text, unique=True)
    # Identificador URL-safe para el perfil público de empresa y filtros de
    # la bolsa de trabajo (/empresas/{slug}). Autogenerado del nombre al
    # crear el tenant; editable por el tenant_admin vía self-service.
    slug: Mapped[str] = mapped_column(Text, unique=True)
    legal_name: Mapped[str | None] = mapped_column(Text)
    logo_url: Mapped[str | None] = mapped_column(Text)
    primary_color: Mapped[str | None] = mapped_column(Text)
    secondary_color: Mapped[str | None] = mapped_column(Text)
    plan_id: Mapped[UUID] = mapped_column(ForeignKey("subscription_plan.id", ondelete="RESTRICT"))
    status: Mapped[TenantStatus] = mapped_column(
        SAEnum(TenantStatus, name="tenant_status", values_callable=lambda e: [m.value for m in e]),
        default=TenantStatus.ACTIVE,
        server_default="active",
    )
    theme_style: Mapped[TenantThemeStyle] = mapped_column(
        SAEnum(
            TenantThemeStyle,
            name="tenant_theme_style",
            values_callable=lambda e: [m.value for m in e],
        ),
        default=TenantThemeStyle.MINIMALISM,
        server_default="minimalism",
    )
    text_size: Mapped[TenantTextSize] = mapped_column(
        SAEnum(
            TenantTextSize,
            name="tenant_text_size",
            values_callable=lambda e: [m.value for m in e],
        ),
        default=TenantTextSize.MEDIUM,
        server_default="medium",
    )
    # Colores de texto: si son None, el frontend calcula/usa un valor por
    # defecto (ver contrastInk y theme.css) en vez de este override explícito.
    title_color: Mapped[str | None] = mapped_column(Text)
    subtitle_color: Mapped[str | None] = mapped_column(Text)
    button_text_color: Mapped[str | None] = mapped_column(Text)
    input_text_color: Mapped[str | None] = mapped_column(Text)
    # Override del nav lateral: si son None, cada estilo visual (theme.css)
    # decide el fondo/texto por defecto.
    nav_bg_color: Mapped[str | None] = mapped_column(Text)
    nav_text_color: Mapped[str | None] = mapped_column(Text)
    subscription_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Configuración por empresa: pesos de ranking, branding, visibilidad
    # del portal de candidato, etc.
    settings: Mapped[dict[str, Any]] = mapped_column(
        JSONB, default=dict, server_default=text("'{}'::jsonb")
    )
