from uuid import UUID

import structlog
from sqlalchemy.exc import IntegrityError

from app.core.pagination import PageParams
from app.core.security.keycloak import Role
from app.modules.tenants.exceptions import TenantInactiveError, TenantNotFoundError
from app.modules.tenants.models import TenantStatus
from app.modules.tenants.repository import TenantRepository
from app.modules.users.exceptions import (
    CannotDeactivateSelfError,
    CannotManageUserError,
    EmailAlreadyExistsError,
    InvalidCredentialsError,
    UserNotFoundError,
)
from app.modules.users.models import AppUser, UserStatus
from app.modules.users.ports import IdentityAdminPort
from app.modules.users.repository import UserRepository
from app.modules.users.schemas import UserUpdate

logger = structlog.get_logger(__name__)

def _split_name(full_name: str) -> tuple[str, str]:
    """`lastName` es un atributo requerido en el User Profile de Keycloak
    (realm-export.json); dejarlo vacío para nombres de una sola palabra hace
    que Keycloak marque la cuenta como incompleta y el login ROPC falle con
    "Account is not fully set up". Se repite el nombre como apellido en ese
    caso en vez de mandar una cadena vacía."""
    first_name, _, last_name = full_name.partition(" ")
    return first_name, last_name or first_name


# Roles que un Administrador Tenant puede gestionar dentro de su empresa.
STAFF_ROLES: frozenset[Role] = frozenset({Role.RH, Role.INTERVIEWER})
# Roles que el Super Administrador puede gestionar vía endpoints de plataforma.
PLATFORM_MANAGEABLE_ROLES: frozenset[Role] = frozenset(
    {Role.TENANT_ADMIN, Role.RH, Role.INTERVIEWER}
)


class UserService:
    """Aprovisiona usuarios en dos almacenes: Keycloak (identidad) y la BD
    (perfil de negocio). Keycloak primero; si la BD falla, se revierte la
    creación en Keycloak para no dejar identidades huérfanas."""

    def __init__(
        self,
        users: UserRepository,
        tenants: TenantRepository,
        identity: IdentityAdminPort,
    ) -> None:
        self._users = users
        self._tenants = tenants
        self._identity = identity

    async def create_user(
        self,
        tenant_id: UUID,
        *,
        email: str,
        full_name: str,
        phone: str | None,
        role: Role,
        permissions: dict[str, object] | None,
        temporary_password: str,
        require_password_change: bool,
        manageable_roles: frozenset[Role],
    ) -> AppUser:
        if role not in manageable_roles:
            raise CannotManageUserError()

        tenant = await self._tenants.get(tenant_id)
        if tenant is None:
            raise TenantNotFoundError()
        if tenant.status != TenantStatus.ACTIVE:
            raise TenantInactiveError()

        first_name, last_name = _split_name(full_name)
        # `temporary_password=False` en Keycloak siempre: ese flag agrega un
        # required action (UPDATE_PASSWORD) que el login ROPC no puede
        # resolver. El "debe cambiar contraseña" se rastrea en la app.
        keycloak_id = await self._identity.create_user(
            email=email,
            first_name=first_name,
            last_name=last_name,
            realm_role=role.value,
            password=temporary_password,
            temporary_password=False,
            tenant_id=tenant_id,
        )

        user = AppUser(
            keycloak_sub=UUID(keycloak_id),
            tenant_id=tenant_id,
            email=email,
            full_name=full_name,
            phone=phone,
            role=role,
            permissions=permissions,
            must_change_password=require_password_change,
        )
        try:
            created = await self._users.add(user)
        except IntegrityError as exc:
            # Revertir en Keycloak: no dejar identidad sin perfil de negocio.
            try:
                await self._identity.delete_user(keycloak_id)
            except Exception:
                logger.exception("keycloak_rollback_failed", keycloak_id=keycloak_id)
            raise EmailAlreadyExistsError() from exc

        logger.info(
            "user_created",
            user_id=str(created.id),
            tenant_id=str(tenant_id),
            role=role.value,
        )
        return created

    async def get_user(self, tenant_id: UUID, user_id: UUID) -> AppUser:
        user = await self._users.get(tenant_id, user_id)
        if user is None:
            raise UserNotFoundError()
        return user

    async def list_users(
        self, tenant_id: UUID, params: PageParams
    ) -> tuple[list[AppUser], int]:
        return await self._users.list(tenant_id, limit=params.size, offset=params.offset)

    async def list_interviewers(self, tenant_id: UUID) -> list[AppUser]:
        """Activos con rol RH o interviewer, para el selector de entrevistas."""
        return await self._users.list_by_roles(tenant_id, [Role.RH, Role.INTERVIEWER])

    async def update_user(
        self,
        tenant_id: UUID,
        user_id: UUID,
        data: UserUpdate,
        *,
        actor_role: Role,
        manageable_roles: frozenset[Role],
        actor_keycloak_sub: UUID | None = None,
    ) -> AppUser:
        user = await self.get_user(tenant_id, user_id)

        changes = data.model_dump(
            exclude_unset=True, exclude={"temporary_password", "require_password_change"}
        )

        # Antes que nada y sin importar el filtro de roles (que hoy bloquea
        # esto solo por coincidencia): nadie se desactiva a sí mismo. Se
        # compara por keycloak_sub (viene del JWT) para no depender de una
        # fila `app_user` del actor.
        if (
            changes.get("status") == UserStatus.INACTIVE
            and actor_keycloak_sub is not None
            and user.keycloak_sub == actor_keycloak_sub
        ):
            raise CannotDeactivateSelfError()

        if user.role not in manageable_roles:
            raise CannotManageUserError()

        new_role = changes.pop("role", None)
        if new_role is not None and new_role != user.role:
            if new_role not in manageable_roles:
                raise CannotManageUserError()
            if user.keycloak_sub:
                await self._identity.update_realm_role(
                    str(user.keycloak_sub), old_role=user.role.value, new_role=new_role.value
                )
            user.role = new_role

        new_status = changes.get("status")
        if new_status is not None and new_status != user.status:
            # Solo quien desactivó (o super_admin) puede reactivar: si fue
            # super_admin, un tenant_admin no puede revertirlo.
            if (
                new_status == UserStatus.ACTIVE
                and user.deactivated_by == Role.SUPER_ADMIN
                and actor_role != Role.SUPER_ADMIN
            ):
                raise CannotManageUserError()
            if user.keycloak_sub:
                await self._identity.set_user_enabled(
                    str(user.keycloak_sub), new_status == UserStatus.ACTIVE
                )
            user.deactivated_by = actor_role if new_status == UserStatus.INACTIVE else None

        new_email = changes.get("email")
        if new_email is not None and new_email != user.email and user.keycloak_sub:
            full_name = changes.get("full_name", user.full_name)
            first_name, last_name = _split_name(full_name)
            await self._identity.update_profile(
                str(user.keycloak_sub), email=new_email, first_name=first_name, last_name=last_name
            )

        for field, value in changes.items():
            setattr(user, field, value)

        if data.temporary_password and user.keycloak_sub:
            await self._identity.reset_password(
                str(user.keycloak_sub), data.temporary_password, False
            )
            user.must_change_password = (
                data.require_password_change if data.require_password_change is not None else True
            )

        if new_email is not None:
            try:
                await self._users.flush()
            except IntegrityError as exc:
                raise EmailAlreadyExistsError() from exc

        return user

    async def deactivate_user(
        self,
        tenant_id: UUID,
        user_id: UUID,
        *,
        actor_role: Role,
        manageable_roles: frozenset[Role],
        actor_keycloak_sub: UUID | None = None,
    ) -> AppUser:
        """Baja lógica: el expediente y la trazabilidad se conservan."""
        return await self.update_user(
            tenant_id,
            user_id,
            UserUpdate(status=UserStatus.INACTIVE),
            actor_role=actor_role,
            manageable_roles=manageable_roles,
            actor_keycloak_sub=actor_keycloak_sub,
        )

    async def reset_password(
        self,
        tenant_id: UUID,
        user_id: UUID,
        *,
        temporary_password: str,
        require_password_change: bool,
        manageable_roles: frozenset[Role],
    ) -> None:
        user = await self.get_user(tenant_id, user_id)
        if user.role not in manageable_roles:
            raise CannotManageUserError()
        if user.keycloak_sub is None:
            raise UserNotFoundError()
        await self._identity.reset_password(str(user.keycloak_sub), temporary_password, False)
        user.must_change_password = require_password_change
        await self._users.flush()

    async def change_own_password(
        self,
        tenant_id: UUID,
        keycloak_sub: UUID,
        *,
        username: str,
        current_password: str,
        new_password: str,
    ) -> None:
        """Cambio de contraseña self-service: requiere confirmar la actual.

        Busca el perfil en la propia sesión del servicio (no reutiliza el
        `AppUser` de `CurrentAppUser`, que vive en otra sesión/transacción y
        cuyos cambios no se reflejarían al hacer flush aquí).
        """
        profile = await self._users.get_by_keycloak_sub(tenant_id, keycloak_sub)
        if profile is None or profile.status != UserStatus.ACTIVE or profile.keycloak_sub is None:
            raise UserNotFoundError()
        if not await self._identity.verify_password(username, current_password):
            raise InvalidCredentialsError()
        await self._identity.reset_password(str(profile.keycloak_sub), new_password, False)
        profile.must_change_password = False
        await self._users.flush()
