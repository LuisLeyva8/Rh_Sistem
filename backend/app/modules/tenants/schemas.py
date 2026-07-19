from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.modules.tenants.models import TenantStatus, TenantTextSize, TenantThemeStyle


class PlanCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    description: str | None = None
    limits: dict[str, Any] = Field(default_factory=dict)
    price_monthly: Decimal | None = Field(
        default=None, ge=0, le=999999, max_digits=8, decimal_places=2
    )
    is_active: bool = True


class PlanUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    description: str | None = None
    limits: dict[str, Any] | None = None
    price_monthly: Decimal | None = Field(
        default=None, ge=0, le=999999, max_digits=8, decimal_places=2
    )
    is_active: bool | None = None


class PlanRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    description: str | None
    limits: dict[str, Any]
    price_monthly: Decimal | None
    is_active: bool
    created_at: datetime


HEX_COLOR_PATTERN = r"^#[0-9A-Fa-f]{6}$"


SLUG_PATTERN = r"^[a-z0-9]+(-[a-z0-9]+)*$"


class TenantCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    # Autogenerado del nombre si se omite (ver TenantService.create_tenant).
    slug: str | None = Field(default=None, min_length=3, max_length=80, pattern=SLUG_PATTERN)
    legal_name: str | None = None
    logo_url: str | None = None
    primary_color: str | None = Field(default=None, pattern=HEX_COLOR_PATTERN)
    secondary_color: str | None = Field(default=None, pattern=HEX_COLOR_PATTERN)
    theme_style: TenantThemeStyle = TenantThemeStyle.MINIMALISM
    text_size: TenantTextSize = TenantTextSize.MEDIUM
    title_color: str | None = Field(default=None, pattern=HEX_COLOR_PATTERN)
    subtitle_color: str | None = Field(default=None, pattern=HEX_COLOR_PATTERN)
    button_text_color: str | None = Field(default=None, pattern=HEX_COLOR_PATTERN)
    input_text_color: str | None = Field(default=None, pattern=HEX_COLOR_PATTERN)
    nav_bg_color: str | None = Field(default=None, pattern=HEX_COLOR_PATTERN)
    nav_text_color: str | None = Field(default=None, pattern=HEX_COLOR_PATTERN)
    plan_id: UUID
    subscription_expires_at: datetime | None = None
    settings: dict[str, Any] = Field(default_factory=dict)


class TenantUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    slug: str | None = Field(default=None, min_length=3, max_length=80, pattern=SLUG_PATTERN)
    legal_name: str | None = None
    logo_url: str | None = None
    primary_color: str | None = Field(default=None, pattern=HEX_COLOR_PATTERN)
    secondary_color: str | None = Field(default=None, pattern=HEX_COLOR_PATTERN)
    theme_style: TenantThemeStyle | None = None
    text_size: TenantTextSize | None = None
    title_color: str | None = Field(default=None, pattern=HEX_COLOR_PATTERN)
    subtitle_color: str | None = Field(default=None, pattern=HEX_COLOR_PATTERN)
    button_text_color: str | None = Field(default=None, pattern=HEX_COLOR_PATTERN)
    input_text_color: str | None = Field(default=None, pattern=HEX_COLOR_PATTERN)
    nav_bg_color: str | None = Field(default=None, pattern=HEX_COLOR_PATTERN)
    nav_text_color: str | None = Field(default=None, pattern=HEX_COLOR_PATTERN)
    plan_id: UUID | None = None
    status: TenantStatus | None = None
    subscription_expires_at: datetime | None = None
    settings: dict[str, Any] | None = None


class TenantRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    slug: str
    legal_name: str | None
    logo_url: str | None
    primary_color: str | None
    secondary_color: str | None
    theme_style: TenantThemeStyle
    text_size: TenantTextSize
    title_color: str | None
    subtitle_color: str | None
    button_text_color: str | None
    input_text_color: str | None
    nav_bg_color: str | None
    nav_text_color: str | None
    plan_id: UUID
    status: TenantStatus
    subscription_expires_at: datetime | None
    settings: dict[str, Any]
    created_at: datetime


class TenantAppearanceRead(BaseModel):
    """Vista acotada para autoservicio del tenant_admin: sin plan/status/settings."""

    model_config = ConfigDict(from_attributes=True)

    theme_style: TenantThemeStyle
    text_size: TenantTextSize
    primary_color: str | None
    secondary_color: str | None
    title_color: str | None
    subtitle_color: str | None
    button_text_color: str | None
    input_text_color: str | None
    nav_bg_color: str | None
    nav_text_color: str | None
    logo_url: str | None


class TenantAppearanceUpdate(BaseModel):
    theme_style: TenantThemeStyle | None = None
    text_size: TenantTextSize | None = None
    primary_color: str | None = Field(default=None, pattern=HEX_COLOR_PATTERN)
    secondary_color: str | None = Field(default=None, pattern=HEX_COLOR_PATTERN)
    title_color: str | None = Field(default=None, pattern=HEX_COLOR_PATTERN)
    subtitle_color: str | None = Field(default=None, pattern=HEX_COLOR_PATTERN)
    button_text_color: str | None = Field(default=None, pattern=HEX_COLOR_PATTERN)
    input_text_color: str | None = Field(default=None, pattern=HEX_COLOR_PATTERN)
    nav_bg_color: str | None = Field(default=None, pattern=HEX_COLOR_PATTERN)
    nav_text_color: str | None = Field(default=None, pattern=HEX_COLOR_PATTERN)
