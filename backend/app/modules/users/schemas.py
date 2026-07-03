from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.core.security.keycloak import Role
from app.modules.users.models import UserStatus


class UserCreate(BaseModel):
    """Alta de personal operativo por el Administrador Tenant."""

    email: EmailStr
    full_name: str = Field(min_length=1, max_length=200)
    phone: str | None = None
    role: Literal[Role.RH, Role.INTERVIEWER] = Role.RH
    permissions: dict[str, Any] | None = None
    temporary_password: str = Field(min_length=8, max_length=128)
    require_password_change: bool = True


class TenantAdminCreate(BaseModel):
    """Alta de Administrador Tenant por el Super Administrador."""

    email: EmailStr
    full_name: str = Field(min_length=1, max_length=200)
    phone: str | None = None
    temporary_password: str = Field(min_length=8, max_length=128)
    require_password_change: bool = True


class UserUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=200)
    phone: str | None = None
    permissions: dict[str, Any] | None = None
    status: UserStatus | None = None


class PasswordReset(BaseModel):
    temporary_password: str = Field(min_length=8, max_length=128)
    require_password_change: bool = True


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    tenant_id: UUID | None
    email: str
    full_name: str
    phone: str | None
    role: Role
    status: UserStatus
    permissions: dict[str, Any] | None
    created_at: datetime
