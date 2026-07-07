import builtins
from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security.keycloak import Role
from app.modules.users.models import AppUser, UserStatus


class UserRepository:
    """Acceso a datos de usuarios. Todos los métodos de lectura filtran por
    tenant_id explícitamente (primera capa); RLS es la segunda."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, user: AppUser) -> AppUser:
        self._session.add(user)
        await self._session.flush()
        await self._session.refresh(user)
        return user

    async def flush(self) -> None:
        await self._session.flush()

    async def get(self, tenant_id: UUID, user_id: UUID) -> AppUser | None:
        result = await self._session.scalars(
            select(AppUser).where(AppUser.id == user_id, AppUser.tenant_id == tenant_id)
        )
        return result.first()

    async def get_by_keycloak_sub(self, tenant_id: UUID, keycloak_sub: UUID) -> AppUser | None:
        result = await self._session.scalars(
            select(AppUser).where(
                AppUser.keycloak_sub == keycloak_sub, AppUser.tenant_id == tenant_id
            )
        )
        return result.first()

    async def list(
        self, tenant_id: UUID, *, limit: int, offset: int
    ) -> tuple[list[AppUser], int]:
        base_filter = AppUser.tenant_id == tenant_id
        total = await self._session.scalar(
            select(func.count()).select_from(AppUser).where(base_filter)
        )
        result = await self._session.scalars(
            select(AppUser)
            .where(base_filter)
            .order_by(AppUser.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(result), total or 0

    async def list_by_roles(
        self, tenant_id: UUID, roles: Sequence[Role]
    ) -> builtins.list[AppUser]:
        """Activos con alguno de esos roles — usado para notificar resultado
        de pruebas a RH/tenant_admin."""
        result = await self._session.scalars(
            select(AppUser).where(
                AppUser.tenant_id == tenant_id,
                AppUser.role.in_(roles),
                AppUser.status == UserStatus.ACTIVE,
            )
        )
        return list(result)
