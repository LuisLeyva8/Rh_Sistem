from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, File, Query, UploadFile

from app.core.keycloak_admin import KeycloakAdminClient, get_keycloak_admin
from app.core.pagination import Page, PageParams
from app.core.security.dependencies import require_role
from app.core.security.keycloak import Role
from app.core.storage import StoragePort, get_logos_storage
from app.db.session import PlatformSession
from app.modules.messaging.adapters import MessageSenderPort, get_message_sender
from app.modules.tenants.repository import PlanRepository, TenantRepository
from app.modules.tenants.schemas import (
    PlanCreate,
    PlanRead,
    PlanUpdate,
    TenantCreate,
    TenantRead,
    TenantUpdate,
)
from app.modules.tenants.service import TenantService
from app.modules.users.repository import UserRepository
from app.modules.users.schemas import TenantAdminCreate, UserRead, UserUpdate
from app.modules.users.service import PLATFORM_MANAGEABLE_ROLES, UserService
from app.modules.users.verification import EmailVerificationTokenRepository

router = APIRouter(
    prefix="/api/v1/admin",
    tags=["platform-admin"],
    dependencies=[Depends(require_role(Role.SUPER_ADMIN))],
)

PageQuery = Annotated[PageParams, Query()]


def _tenant_service(
    session: PlatformSession,
    storage: Annotated[StoragePort, Depends(get_logos_storage)],
) -> TenantService:
    return TenantService(TenantRepository(session), PlanRepository(session), storage)


def _user_service(
    session: PlatformSession,
    identity: Annotated[KeycloakAdminClient, Depends(get_keycloak_admin)],
    message_sender: Annotated[MessageSenderPort, Depends(get_message_sender)],
) -> UserService:
    return UserService(
        UserRepository(session),
        TenantRepository(session),
        identity,
        message_sender,
        EmailVerificationTokenRepository(session),
    )


TenantServiceDep = Annotated[TenantService, Depends(_tenant_service)]
UserServiceDep = Annotated[UserService, Depends(_user_service)]


# --- Planes de suscripción ---


@router.get("/plans", response_model=Page[PlanRead])
async def list_plans(service: TenantServiceDep, params: PageQuery) -> Page[PlanRead]:
    items, total = await service.list_plans(params)
    return Page(
        items=[PlanRead.model_validate(p) for p in items],
        total=total,
        page=params.page,
        size=params.size,
    )


@router.post("/plans", response_model=PlanRead, status_code=201)
async def create_plan(service: TenantServiceDep, data: PlanCreate) -> PlanRead:
    return PlanRead.model_validate(await service.create_plan(data))


@router.patch("/plans/{plan_id}", response_model=PlanRead)
async def update_plan(service: TenantServiceDep, plan_id: UUID, data: PlanUpdate) -> PlanRead:
    return PlanRead.model_validate(await service.update_plan(plan_id, data))


# --- Empresas (tenants) ---


@router.get("/tenants", response_model=Page[TenantRead])
async def list_tenants(service: TenantServiceDep, params: PageQuery) -> Page[TenantRead]:
    items, total = await service.list_tenants(params)
    return Page(
        items=[TenantRead.model_validate(t) for t in items],
        total=total,
        page=params.page,
        size=params.size,
    )


@router.post("/tenants", response_model=TenantRead, status_code=201)
async def create_tenant(service: TenantServiceDep, data: TenantCreate) -> TenantRead:
    return TenantRead.model_validate(await service.create_tenant(data))


@router.get("/tenants/{tenant_id}", response_model=TenantRead)
async def get_tenant(service: TenantServiceDep, tenant_id: UUID) -> TenantRead:
    return TenantRead.model_validate(await service.get_tenant(tenant_id))


@router.patch("/tenants/{tenant_id}", response_model=TenantRead)
async def update_tenant(
    service: TenantServiceDep, tenant_id: UUID, data: TenantUpdate
) -> TenantRead:
    return TenantRead.model_validate(await service.update_tenant(tenant_id, data))


@router.post("/tenants/{tenant_id}/logo", response_model=TenantRead)
async def upload_tenant_logo(
    service: TenantServiceDep,
    tenant_id: UUID,
    file: Annotated[UploadFile, File()],
) -> TenantRead:
    """Sube el logo de la empresa (PNG/JPEG, máx 5 MB) a MinIO."""
    data = await file.read()
    tenant = await service.upload_logo(
        tenant_id, content_type=file.content_type or "application/octet-stream", data=data
    )
    return TenantRead.model_validate(tenant)


# --- Administradores de tenant ---


@router.get("/tenants/{tenant_id}/users", response_model=Page[UserRead])
async def list_tenant_users(
    service: UserServiceDep, tenant_id: UUID, params: PageQuery
) -> Page[UserRead]:
    """Personal (administradores, RH, entrevistadores) dado de alta en la empresa."""
    items, total = await service.list_users(tenant_id, params)
    return Page(
        items=[UserRead.model_validate(u) for u in items],
        total=total,
        page=params.page,
        size=params.size,
    )


@router.post("/tenants/{tenant_id}/admins", response_model=UserRead, status_code=201)
async def create_tenant_admin(
    service: UserServiceDep, tenant_id: UUID, data: TenantAdminCreate
) -> UserRead:
    """Crea el usuario Administrador Tenant en Keycloak y en la BD."""
    user = await service.create_user(
        tenant_id,
        email=data.email,
        full_name=data.full_name,
        phone=data.phone,
        role=Role.TENANT_ADMIN,
        permissions=None,
        temporary_password=data.temporary_password,
        require_password_change=data.require_password_change,
        manageable_roles=PLATFORM_MANAGEABLE_ROLES,
    )
    return UserRead.model_validate(user)


@router.patch("/tenants/{tenant_id}/users/{user_id}", response_model=UserRead)
async def update_tenant_user(
    service: UserServiceDep, tenant_id: UUID, user_id: UUID, data: UserUpdate
) -> UserRead:
    """Edita datos, permisos o estado (activar/desactivar) de un miembro del personal.

    super_admin siempre puede reactivar, sin importar quién haya desactivado.
    """
    user = await service.update_user(
        tenant_id,
        user_id,
        data,
        actor_role=Role.SUPER_ADMIN,
        manageable_roles=PLATFORM_MANAGEABLE_ROLES,
    )
    return UserRead.model_validate(user)


@router.delete("/tenants/{tenant_id}/users/{user_id}", response_model=UserRead)
async def deactivate_tenant_user(
    service: UserServiceDep, tenant_id: UUID, user_id: UUID
) -> UserRead:
    """Baja lógica (status=inactive + deshabilitado en Keycloak). No hay borrado físico."""
    user = await service.deactivate_user(
        tenant_id, user_id, actor_role=Role.SUPER_ADMIN, manageable_roles=PLATFORM_MANAGEABLE_ROLES
    )
    return UserRead.model_validate(user)
