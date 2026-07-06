from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import get_settings
from app.core.security.dependencies import CurrentTenantId

_engine: AsyncEngine | None = None
_sessionmaker: async_sessionmaker[AsyncSession] | None = None


def get_engine() -> AsyncEngine:
    global _engine
    if _engine is None:
        settings = get_settings()
        _engine = create_async_engine(
            settings.database_url,
            pool_pre_ping=True,
            pool_size=settings.db_pool_size,
            max_overflow=settings.db_max_overflow,
            pool_recycle=settings.db_pool_recycle_seconds,
        )
    return _engine


def get_sessionmaker() -> async_sessionmaker[AsyncSession]:
    global _sessionmaker
    if _sessionmaker is None:
        _sessionmaker = async_sessionmaker(get_engine(), expire_on_commit=False)
    return _sessionmaker


async def get_session() -> AsyncIterator[AsyncSession]:
    """Dependencia FastAPI: una sesión por request."""
    async with get_sessionmaker()() as session:
        yield session


async def get_tenant_scoped_session(tenant_id: CurrentTenantId) -> AsyncIterator[AsyncSession]:
    """Sesión con transacción por request y GUC `app.current_tenant`.

    Las políticas RLS de PostgreSQL usan ese GUC como segunda capa de
    aislamiento: aunque un repositorio olvide filtrar por tenant, la base
    no devuelve filas de otros tenants. Commit al cerrar el request;
    rollback si el endpoint lanza excepción.
    """
    async with get_sessionmaker()() as session:
        async with session.begin():
            await session.execute(
                text("SELECT set_config('app.current_tenant', :tenant_id, true)"),
                {"tenant_id": str(tenant_id)},
            )
            yield session


async def get_platform_session() -> AsyncIterator[AsyncSession]:
    """Sesión para endpoints de plataforma (super_admin): salta RLS vía GUC.

    El guard de rol vive en el router (require_role); esta dependencia solo
    marca la transacción como operación de plataforma.
    """
    async with get_sessionmaker()() as session:
        async with session.begin():
            await session.execute(text("SELECT set_config('app.bypass_rls', 'on', true)"))
            yield session


TenantScopedSession = Annotated[AsyncSession, Depends(get_tenant_scoped_session)]
PlatformSession = Annotated[AsyncSession, Depends(get_platform_session)]


async def dispose_engine() -> None:
    global _engine, _sessionmaker
    if _engine is not None:
        await _engine.dispose()
        _engine = None
        _sessionmaker = None
