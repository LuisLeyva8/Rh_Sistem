import secrets
import string
from datetime import UTC, datetime
from uuid import UUID

import structlog
from sqlalchemy.exc import IntegrityError

from app.core.config import get_settings
from app.core.pagination import PageParams
from app.core.security.keycloak import Role
from app.modules.messaging.adapters import MessageSenderPort
from app.modules.tenants.exceptions import TenantInactiveError, TenantNotFoundError
from app.modules.tenants.models import TenantStatus
from app.modules.tenants.repository import TenantRepository
from app.modules.users.exceptions import (
    CannotDeactivateSelfError,
    CannotManageUserError,
    EmailAlreadyExistsError,
    InvalidCredentialsError,
    InvalidVerificationTokenError,
    UserAlreadyVerifiedError,
    UserNotFoundError,
)
from app.modules.users.models import AppUser, UserStatus
from app.modules.users.ports import IdentityAdminPort
from app.modules.users.repository import UserRepository
from app.modules.users.schemas import UserUpdate
from app.modules.users.verification import (
    EmailVerificationTokenRepository,
    build_verification_link,
    is_token_valid,
)
from app.modules.workflows.blocks import MessageChannel

logger = structlog.get_logger(__name__)

_PASSWORD_ALPHABET = string.ascii_letters + string.digits


def generate_temporary_password(length: int = 12) -> str:
    return "".join(secrets.choice(_PASSWORD_ALPHABET) for _ in range(length))


async def _send_temporary_password_email(
    sender: MessageSenderPort, *, email: str, full_name: str, temporary_password: str, reset: bool
) -> None:
    """Best-effort: si el correo falla no debe tumbar el alta/reset, el
    administrador puede comunicar la contraseña por otro medio."""
    product = get_settings().smtp_from_name
    action = "Se restableció la contraseña de tu cuenta" if reset else "Se creó tu cuenta"
    try:
        await sender.send(
            channel=MessageChannel.EMAIL,
            recipient=email,
            subject="Tu contraseña temporal",
            body=(
                f"Hola {full_name},\n\n"
                f"{action} en {product}.\n"
                f"Usuario: {email}\n"
                f"Contraseña temporal: {temporary_password}\n\n"
                "Al iniciar sesión se te pedirá establecer una nueva contraseña."
            ),
        )
    except Exception:
        logger.exception("temporary_password_email_failed", recipient=email)


async def _send_verification_email(
    sender: MessageSenderPort, *, email: str, full_name: str, raw_token: str
) -> None:
    """Best-effort: si el correo falla, el administrador puede compartir el
    enlace por otro medio (la fila del token sigue viva)."""
    settings = get_settings()
    link = build_verification_link(raw_token)
    try:
        await sender.send(
            channel=MessageChannel.EMAIL,
            recipient=email,
            subject="Confirma tu correo",
            body=(
                f"Hola {full_name},\n\n"
                f"Confirma tu correo para activar tu cuenta en {settings.smtp_from_name}:\n"
                f"{link}\n\n"
                f"El enlace vence en {settings.email_verification_ttl_hours} horas."
            ),
        )
    except Exception:
        logger.exception("verification_email_failed", recipient=email)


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
        message_sender: MessageSenderPort,
        verification_tokens: EmailVerificationTokenRepository,
    ) -> None:
        self._users = users
        self._tenants = tenants
        self._identity = identity
        self._message_sender = message_sender
        self._verification_tokens = verification_tokens

    async def create_user(
        self,
        tenant_id: UUID,
        *,
        email: str,
        full_name: str,
        phone: str | None,
        role: Role,
        permissions: dict[str, object] | None,
        temporary_password: str | None,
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

        generated_password = temporary_password is None
        if temporary_password is None:
            temporary_password = generate_temporary_password()

        first_name, last_name = _split_name(full_name)
        # `temporary_password=False` en Keycloak siempre: ese flag agrega un
        # required action (UPDATE_PASSWORD) que el login ROPC no puede
        # resolver. El "debe cambiar contraseña" se rastrea en la app.
        # `enabled=False`: la cuenta queda sin acceso hasta que confirme su
        # correo (ver `verify_email`); Keycloak ya rechaza el login ROPC de
        # una cuenta deshabilitada, sin necesitar un required action.
        keycloak_id = await self._identity.create_user(
            email=email,
            first_name=first_name,
            last_name=last_name,
            realm_role=role.value,
            password=temporary_password,
            temporary_password=False,
            tenant_id=tenant_id,
            enabled=False,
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
            status=UserStatus.PENDING_VERIFICATION,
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
        if generated_password:
            await _send_temporary_password_email(
                self._message_sender,
                email=email,
                full_name=full_name,
                temporary_password=temporary_password,
                reset=False,
            )
        _, raw_token = await self._verification_tokens.create(
            tenant_id=tenant_id, user_id=created.id
        )
        await _send_verification_email(
            self._message_sender, email=email, full_name=full_name, raw_token=raw_token
        )
        return created

    async def verify_email(self, raw_token: str) -> AppUser:
        """Canjea el enlace de verificación: activa la cuenta en BD y en
        Keycloak. Corre con sesión de plataforma (endpoint público, sin
        contexto de tenant); el tenant lo aporta la fila del token."""
        token = await self._verification_tokens.get_by_raw_token(raw_token)
        if token is None or not is_token_valid(token):
            raise InvalidVerificationTokenError()
        user = await self._users.get(token.tenant_id, token.user_id)
        if user is None:
            raise InvalidVerificationTokenError()
        if user.status != UserStatus.PENDING_VERIFICATION:
            raise UserAlreadyVerifiedError()

        token.used_at = datetime.now(UTC)
        user.status = UserStatus.ACTIVE
        if user.keycloak_sub:
            await self._identity.verify_email(str(user.keycloak_sub))
        await self._users.flush()
        logger.info("user_email_verified", user_id=str(user.id))
        return user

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
        temporary_password: str | None,
        require_password_change: bool,
        manageable_roles: frozenset[Role],
    ) -> None:
        user = await self.get_user(tenant_id, user_id)
        if user.role not in manageable_roles:
            raise CannotManageUserError()
        if user.keycloak_sub is None:
            raise UserNotFoundError()

        generated_password = temporary_password is None
        if temporary_password is None:
            temporary_password = generate_temporary_password()

        await self._identity.reset_password(str(user.keycloak_sub), temporary_password, False)
        user.must_change_password = require_password_change
        await self._users.flush()
        if generated_password:
            await _send_temporary_password_email(
                self._message_sender,
                email=user.email,
                full_name=user.full_name,
                temporary_password=temporary_password,
                reset=True,
            )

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
