from enum import StrEnum
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Text
from sqlalchemy import Enum as SAEnum
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.security.keycloak import Role
from app.db.base import Base, TimestampMixin


class UserStatus(StrEnum):
    ACTIVE = "active"
    INACTIVE = "inactive"


class AppUser(TimestampMixin, Base):
    __tablename__ = "app_user"
    __table_args__ = (
        # Invariante multi-tenant: super_admin no pertenece a ningún tenant;
        # todos los demás roles pertenecen a exactamente uno.
        CheckConstraint(
            "(role = 'super_admin') = (tenant_id IS NULL)",
            name="ck_app_user_super_admin_no_tenant",
        ),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    keycloak_sub: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True), unique=True)
    tenant_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("tenant.id", ondelete="RESTRICT"), index=True
    )
    email: Mapped[str] = mapped_column(Text, unique=True)
    full_name: Mapped[str] = mapped_column(Text)
    phone: Mapped[str | None] = mapped_column(Text)
    role: Mapped[Role] = mapped_column(
        SAEnum(Role, name="user_role", values_callable=lambda e: [m.value for m in e])
    )
    status: Mapped[UserStatus] = mapped_column(
        SAEnum(UserStatus, name="user_status", values_callable=lambda e: [m.value for m in e]),
        default=UserStatus.ACTIVE,
        server_default="active",
    )
    # Rol de quien desactivó al usuario (None si está activo o nunca fue
    # desactivado). Si fue super_admin, solo super_admin puede reactivarlo;
    # si fue tenant_admin, ambos pueden.
    deactivated_by: Mapped[Role | None] = mapped_column(
        SAEnum(Role, name="user_role", values_callable=lambda e: [m.value for m in e])
    )
    # Permisos finos por usuario (ej. {"can_create_vacancies": true});
    # se evalúan en fases posteriores.
    permissions: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    # Fuerza cambio de contraseña en el próximo login. Se gestiona a nivel
    # app (no como `temporary` credential de Keycloak): ese mecanismo agrega
    # un required action que el login propio (ROPC/direct-grant) no puede
    # resolver, dejando al usuario bloqueado con "Account is not fully set up".
    must_change_password: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="false"
    )
