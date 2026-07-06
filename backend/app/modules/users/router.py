from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from app.core.keycloak_admin import KeycloakAdminClient, get_keycloak_admin
from app.core.pagination import Page, PageParams
from app.core.security.dependencies import CurrentTenantId, CurrentUser, require_role
from app.core.security.keycloak import AuthenticatedUser, Role
from app.db.session import TenantScopedSession
from app.modules.tenants.repository import TenantRepository
from app.modules.users.repository import UserRepository
from app.modules.users.schemas import PasswordReset, UserCreate, UserRead, UserUpdate
from app.modules.users.service import STAFF_ROLES, UserService

router = APIRouter(prefix="/api/v1", tags=["users"])

PageQuery = Annotated[PageParams, Query()]

_tenant_admin_guard = Depends(require_role(Role.TENANT_ADMIN))


def _user_service(
    session: TenantScopedSession,
    identity: Annotated[KeycloakAdminClient, Depends(get_keycloak_admin)],
) -> UserService:
    return UserService(UserRepository(session), TenantRepository(session), identity)


UserServiceDep = Annotated[UserService, Depends(_user_service)]


@router.get("/me", response_model=AuthenticatedUser)
async def read_me(user: CurrentUser) -> AuthenticatedUser:
    """Identidad del usuario autenticado según su token de Keycloak."""
    return user


@router.get("/admin/ping")
async def admin_ping(
    user: Annotated[AuthenticatedUser, Depends(require_role(Role.SUPER_ADMIN))],
) -> dict[str, str]:
    """Endpoint de prueba: solo accesible con rol super_admin."""
    return {"status": "ok", "scope": "platform"}


# --- Gestión de usuarios del tenant (Administrador Tenant) ---


@router.get("/users", response_model=Page[UserRead], dependencies=[_tenant_admin_guard])
async def list_users(
    service: UserServiceDep, tenant_id: CurrentTenantId, params: PageQuery
) -> Page[UserRead]:
    items, total = await service.list_users(tenant_id, params)
    return Page(
        items=[UserRead.model_validate(u) for u in items],
        total=total,
        page=params.page,
        size=params.size,
    )


@router.post(
    "/users", response_model=UserRead, status_code=201, dependencies=[_tenant_admin_guard]
)
async def create_user(
    service: UserServiceDep, tenant_id: CurrentTenantId, data: UserCreate
) -> UserRead:
    """Alta de usuario RH o Entrevistador dentro de la empresa propia."""
    user = await service.create_user(
        tenant_id,
        email=data.email,
        full_name=data.full_name,
        phone=data.phone,
        role=data.role,
        permissions=data.permissions,
        temporary_password=data.temporary_password,
        require_password_change=data.require_password_change,
        manageable_roles=STAFF_ROLES,
    )
    return UserRead.model_validate(user)


@router.get("/users/{user_id}", response_model=UserRead, dependencies=[_tenant_admin_guard])
async def get_user(
    service: UserServiceDep, tenant_id: CurrentTenantId, user_id: UUID
) -> UserRead:
    return UserRead.model_validate(await service.get_user(tenant_id, user_id))


@router.patch("/users/{user_id}", response_model=UserRead, dependencies=[_tenant_admin_guard])
async def update_user(
    service: UserServiceDep, tenant_id: CurrentTenantId, user_id: UUID, data: UserUpdate
) -> UserRead:
    user = await service.update_user(
        tenant_id, user_id, data, actor_role=Role.TENANT_ADMIN, manageable_roles=STAFF_ROLES
    )
    return UserRead.model_validate(user)


@router.delete("/users/{user_id}", response_model=UserRead, dependencies=[_tenant_admin_guard])
async def deactivate_user(
    service: UserServiceDep, tenant_id: CurrentTenantId, user_id: UUID
) -> UserRead:
    """Baja lógica (status=inactive + deshabilitado en Keycloak).

    No hay borrado físico: el usuario queda referenciado por auditoría
    y procesos históricos. Si el mismo usuario fue desactivado antes por
    super_admin, un tenant_admin no puede reactivarlo (ver `update_user`).
    """
    user = await service.deactivate_user(
        tenant_id, user_id, actor_role=Role.TENANT_ADMIN, manageable_roles=STAFF_ROLES
    )
    return UserRead.model_validate(user)


@router.post(
    "/users/{user_id}/reset-password", status_code=204, dependencies=[_tenant_admin_guard]
)
async def reset_password(
    service: UserServiceDep, tenant_id: CurrentTenantId, user_id: UUID, data: PasswordReset
) -> None:
    await service.reset_password(
        tenant_id,
        user_id,
        temporary_password=data.temporary_password,
        require_password_change=data.require_password_change,
        manageable_roles=STAFF_ROLES,
    )
