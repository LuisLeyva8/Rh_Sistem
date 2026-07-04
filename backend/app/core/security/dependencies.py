from collections.abc import Callable, Coroutine
from typing import Annotated
from uuid import UUID

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.audit import AuditActor, set_audit_actor
from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.core.security.keycloak import (
    AuthenticatedUser,
    KeycloakTokenValidator,
    Role,
    get_token_validator,
)
from app.modules.audit.models import AuditActorType

_bearer_scheme = HTTPBearer(auto_error=False)


async def get_current_user(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer_scheme)],
    validator: Annotated[KeycloakTokenValidator, Depends(get_token_validator)],
) -> AuthenticatedUser:
    if credentials is None or not credentials.credentials:
        raise UnauthorizedError("Missing bearer token")
    user = await validator.validate(credentials.credentials)
    # Actor para el middleware de auditoría (Fase 11).
    set_audit_actor(
        request,
        AuditActor(
            actor_type=AuditActorType.USER,
            actor_id=user.sub,
            actor_email=user.email,
            tenant_id=user.tenant_id,
        ),
    )
    return user


CurrentUser = Annotated[AuthenticatedUser, Depends(get_current_user)]


def require_role(
    *roles: Role,
) -> Callable[[AuthenticatedUser], Coroutine[None, None, AuthenticatedUser]]:
    """Dependencia parametrizada: exige al menos uno de los roles dados."""

    async def dependency(user: CurrentUser) -> AuthenticatedUser:
        if not user.has_role(*roles):
            raise ForbiddenError(
                "Insufficient permissions",
                details={"required_roles": [r.value for r in roles]},
            )
        return user

    return dependency


async def get_current_tenant_id(user: CurrentUser) -> UUID:
    """Tenant del usuario autenticado. Endpoints de plataforma (super_admin)
    no deben usar esta dependencia."""
    if user.tenant_id is None:
        raise ForbiddenError("User is not bound to a tenant")
    return user.tenant_id


CurrentTenantId = Annotated[UUID, Depends(get_current_tenant_id)]
