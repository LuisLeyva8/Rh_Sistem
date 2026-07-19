from typing import Protocol
from uuid import UUID


class IdentityAdminPort(Protocol):
    """Puerto hacia el proveedor de identidad (Keycloak en producción).

    UserService depende de esta abstracción, no del cliente concreto,
    para poder sustituirla por un fake en tests.
    """

    async def create_user(
        self,
        *,
        email: str,
        first_name: str,
        last_name: str,
        realm_role: str,
        password: str,
        temporary_password: bool,
        tenant_id: UUID | None,
        enabled: bool = True,
    ) -> str: ...

    async def set_user_enabled(self, user_id: str, enabled: bool) -> None: ...

    async def verify_email(self, user_id: str) -> None: ...

    async def reset_password(self, user_id: str, password: str, temporary: bool) -> None: ...

    async def verify_password(self, username: str, password: str) -> bool: ...

    async def delete_user(self, user_id: str) -> None: ...

    async def update_profile(
        self, user_id: str, *, email: str, first_name: str, last_name: str
    ) -> None: ...

    async def update_realm_role(self, user_id: str, *, old_role: str, new_role: str) -> None: ...
