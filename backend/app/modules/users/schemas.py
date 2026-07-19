from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.core.security.keycloak import AuthenticatedUser, Role
from app.modules.users.models import UserStatus


class UserCreate(BaseModel):
    """Alta de personal operativo por el Administrador Tenant."""

    email: EmailStr
    full_name: str = Field(min_length=1, max_length=200)
    phone: str | None = None
    role: Literal[Role.RH, Role.INTERVIEWER] = Role.RH
    permissions: dict[str, Any] | None = None
    # Si se omite, el sistema genera una contraseña temporal aleatoria y se
    # la envía al usuario por correo.
    temporary_password: str | None = Field(default=None, min_length=8, max_length=128)
    require_password_change: bool = True


class TenantAdminCreate(BaseModel):
    """Alta de Administrador Tenant por el Super Administrador."""

    email: EmailStr
    full_name: str = Field(min_length=1, max_length=200)
    phone: str | None = None
    temporary_password: str | None = Field(default=None, min_length=8, max_length=128)
    require_password_change: bool = True


class UserUpdate(BaseModel):
    # Formato simple (no `EmailStr`): `EmailStr` rechaza dominios especiales/
    # reservados (ej. `.local`, usado por el tenant demo del seed), y aquí solo
    # reeditamos un email ya existente, no se aprovisiona uno nuevo en Keycloak.
    email: str | None = Field(default=None, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    full_name: str | None = Field(default=None, min_length=1, max_length=200)
    phone: str | None = None
    role: Role | None = None
    permissions: dict[str, Any] | None = None
    status: UserStatus | None = None
    temporary_password: str | None = Field(default=None, min_length=8, max_length=128)
    require_password_change: bool | None = None


class PasswordReset(BaseModel):
    temporary_password: str | None = Field(default=None, min_length=8, max_length=128)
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
    deactivated_by: Role | None
    must_change_password: bool
    created_at: datetime


class InterviewerOption(BaseModel):
    """Vista mínima para el selector de entrevistador (RH no ve el listado
    completo de usuarios, solo id/nombre/rol de quienes pueden entrevistar)."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    full_name: str
    role: Role


class MeRead(AuthenticatedUser):
    """Identidad del token + estado de negocio (perfil `app_user`)."""

    must_change_password: bool = False


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


class VerifyEmailRequest(BaseModel):
    token: str = Field(min_length=16, max_length=256)
