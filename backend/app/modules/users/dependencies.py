from typing import Annotated
from uuid import UUID

from fastapi import Depends

from app.core.exceptions import ForbiddenError
from app.core.security.dependencies import CurrentUser
from app.db.session import TenantScopedSession
from app.modules.users.models import AppUser, UserStatus
from app.modules.users.repository import UserRepository


async def get_current_app_user(user: CurrentUser, session: TenantScopedSession) -> AppUser:
    """Perfil de negocio (fila app_user) del usuario autenticado.

    Necesario cuando la autorización depende de datos que no viajan en el
    token: permisos finos por usuario, autoría (created_by), etc.
    """
    if user.tenant_id is None:
        raise ForbiddenError("Platform users have no tenant profile")
    profile = await UserRepository(session).get_by_keycloak_sub(user.tenant_id, UUID(user.sub))
    if profile is None or profile.status != UserStatus.ACTIVE:
        raise ForbiddenError("No active user profile in this tenant")
    return profile


CurrentAppUser = Annotated[AppUser, Depends(get_current_app_user)]
