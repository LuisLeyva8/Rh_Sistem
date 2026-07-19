from typing import Annotated
from uuid import UUID

import structlog
from fastapi import APIRouter, Depends, Query
from sqlalchemy import text

from app.core.keycloak_admin import KeycloakAdminClient, get_keycloak_admin
from app.core.pagination import Page, PageParams
from app.core.ratelimit import rate_limit
from app.core.security.dependencies import CurrentTenantId, CurrentUser, require_role
from app.core.security.keycloak import AuthenticatedUser, Role
from app.db.session import PlatformSession, TenantScopedSession, get_sessionmaker
from app.modules.messaging.adapters import MessageSenderPort, get_message_sender
from app.modules.tenants.repository import TenantRepository
from app.modules.users.repository import UserRepository
from app.modules.users.schemas import (
    ChangePasswordRequest,
    InterviewerOption,
    MeRead,
    PasswordReset,
    UserCreate,
    UserRead,
    UserUpdate,
    VerifyEmailRequest,
)
from app.modules.users.service import STAFF_ROLES, UserService
from app.modules.users.verification import EmailVerificationTokenRepository

logger = structlog.get_logger(__name__)

router = APIRouter(prefix="/api/v1", tags=["users"])

PageQuery = Annotated[PageParams, Query()]

_tenant_admin_guard = Depends(require_role(Role.TENANT_ADMIN))
_staff_guard = Depends(require_role(Role.TENANT_ADMIN, Role.RH))


def _user_service(
    session: TenantScopedSession,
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


UserServiceDep = Annotated[UserService, Depends(_user_service)]


def _public_user_service(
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


PublicUserServiceDep = Annotated[UserService, Depends(_public_user_service)]


@router.post(
    "/users/verify-email",
    response_model=UserRead,
    # Endpoint público (sin Keycloak): blanco de fuerza bruta de tokens.
    dependencies=[Depends(rate_limit("verify-email", limit=20, window_seconds=60))],
)
async def verify_email(service: PublicUserServiceDep, data: VerifyEmailRequest) -> UserRead:
    """Activa la cuenta tras confirmar el correo (link recibido al alta)."""
    return UserRead.model_validate(await service.verify_email(data.token))


@router.get("/me", response_model=MeRead)
async def read_me(user: CurrentUser) -> MeRead:
    """Identidad del usuario autenticado + estado de negocio (perfil app_user).

    Usa una sesión propia (no `TenantScopedSession`): ese dependency exige
    tenant_id y rompería /me para super_admin (usuario de plataforma).
    """
    must_change_password = False
    if user.tenant_id is not None:
        try:
            async with get_sessionmaker()() as session, session.begin():
                await session.execute(
                    text("SELECT set_config('app.current_tenant', :tenant_id, true)"),
                    {"tenant_id": str(user.tenant_id)},
                )
                profile = await UserRepository(session).get_by_keycloak_sub(
                    user.tenant_id, UUID(user.sub)
                )
                if profile is not None:
                    must_change_password = profile.must_change_password
        except Exception:
            # Best-effort: la identidad (del JWT) siempre se devuelve; este
            # flag es un enriquecimiento de negocio, no debe tumbar /me.
            logger.warning("me_profile_lookup_failed", sub=user.sub)
    return MeRead(**user.model_dump(), must_change_password=must_change_password)


@router.post("/me/change-password", status_code=204)
async def change_own_password(
    service: UserServiceDep,
    user: CurrentUser,
    tenant_id: CurrentTenantId,
    data: ChangePasswordRequest,
) -> None:
    """Cambio de contraseña self-service (requiere confirmar la actual)."""
    await service.change_own_password(
        tenant_id,
        UUID(user.sub),
        username=user.username or user.email or "",
        current_password=data.current_password,
        new_password=data.new_password,
    )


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


@router.get(
    "/users/interviewers", response_model=list[InterviewerOption], dependencies=[_staff_guard]
)
async def list_interviewer_options(
    service: UserServiceDep, tenant_id: CurrentTenantId
) -> list[InterviewerOption]:
    """Personal que puede conducir entrevistas (RH o interviewer), para el
    selector de agenda. A diferencia de `/users`, RH también puede leerlo."""
    users = await service.list_interviewers(tenant_id)
    return [InterviewerOption.model_validate(u) for u in users]


@router.get("/users/{user_id}", response_model=UserRead, dependencies=[_tenant_admin_guard])
async def get_user(
    service: UserServiceDep, tenant_id: CurrentTenantId, user_id: UUID
) -> UserRead:
    return UserRead.model_validate(await service.get_user(tenant_id, user_id))


@router.patch("/users/{user_id}", response_model=UserRead, dependencies=[_tenant_admin_guard])
async def update_user(
    service: UserServiceDep,
    tenant_id: CurrentTenantId,
    user_id: UUID,
    data: UserUpdate,
    actor: CurrentUser,
) -> UserRead:
    user = await service.update_user(
        tenant_id,
        user_id,
        data,
        actor_role=Role.TENANT_ADMIN,
        manageable_roles=STAFF_ROLES,
        actor_keycloak_sub=UUID(actor.sub),
    )
    return UserRead.model_validate(user)


@router.delete("/users/{user_id}", response_model=UserRead, dependencies=[_tenant_admin_guard])
async def deactivate_user(
    service: UserServiceDep, tenant_id: CurrentTenantId, user_id: UUID, actor: CurrentUser
) -> UserRead:
    """Baja lógica (status=inactive + deshabilitado en Keycloak).

    No hay borrado físico: el usuario queda referenciado por auditoría
    y procesos históricos. Si el mismo usuario fue desactivado antes por
    super_admin, un tenant_admin no puede reactivarlo (ver `update_user`).
    """
    user = await service.deactivate_user(
        tenant_id,
        user_id,
        actor_role=Role.TENANT_ADMIN,
        manageable_roles=STAFF_ROLES,
        actor_keycloak_sub=UUID(actor.sub),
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
