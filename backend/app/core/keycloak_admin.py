import asyncio
import time
from functools import lru_cache
from typing import Any
from uuid import UUID

import httpx
import structlog

from app.core.config import get_settings
from app.core.exceptions import ConflictError, IdentityProviderError

logger = structlog.get_logger(__name__)

_TOKEN_EXPIRY_MARGIN_SECONDS = 30.0


class KeycloakAdminClient:
    """Cliente de la Keycloak Admin API para aprovisionar usuarios.

    Autentica vía client_credentials con el service account del client
    confidencial (requiere roles realm-management: manage-users, view-users).
    """

    def __init__(
        self,
        base_url: str,
        realm: str,
        client_id: str,
        client_secret: str,
        public_client_id: str,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._realm = realm
        self._client_id = client_id
        self._client_secret = client_secret
        self._public_client_id = public_client_id
        self._token: str | None = None
        self._token_expires_at = 0.0
        self._lock = asyncio.Lock()

    @property
    def _admin_base(self) -> str:
        return f"{self._base_url}/admin/realms/{self._realm}"

    async def _get_token(self) -> str:
        async with self._lock:
            if self._token and time.monotonic() < self._token_expires_at:
                return self._token
            token_url = f"{self._base_url}/realms/{self._realm}/protocol/openid-connect/token"
            try:
                async with httpx.AsyncClient(timeout=10.0) as client:
                    response = await client.post(
                        token_url,
                        data={
                            "grant_type": "client_credentials",
                            "client_id": self._client_id,
                            "client_secret": self._client_secret,
                        },
                    )
                    response.raise_for_status()
            except httpx.HTTPError as exc:
                logger.error("keycloak_admin_token_failed", error=str(exc))
                raise IdentityProviderError("Cannot authenticate against Keycloak") from exc
            payload = response.json()
            self._token = str(payload["access_token"])
            self._token_expires_at = (
                time.monotonic() + float(payload["expires_in"]) - _TOKEN_EXPIRY_MARGIN_SECONDS
            )
            return self._token

    async def _request(
        self,
        method: str,
        path: str,
        *,
        json: Any | None = None,
        params: dict[str, Any] | None = None,
    ) -> httpx.Response:
        token = await self._get_token()
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.request(
                    method,
                    f"{self._admin_base}{path}",
                    json=json,
                    params=params,
                    headers={"Authorization": f"Bearer {token}"},
                )
        except httpx.HTTPError as exc:
            logger.error("keycloak_admin_request_failed", path=path, error=str(exc))
            raise IdentityProviderError("Keycloak admin request failed") from exc
        return response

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
    ) -> str:
        """Crea el usuario, asigna el realm role y devuelve su id (sub).

        `enabled=False` deja la cuenta sin acceso hasta verificar el correo
        (ver `UserService.create_user`): Keycloak rechaza el login ROPC de
        una cuenta deshabilitada, sin necesidad de un required action que
        rompería ese flujo (ver comentario en `UserService._split_name`).
        """
        payload: dict[str, Any] = {
            "username": email,
            "email": email,
            "firstName": first_name,
            "lastName": last_name,
            "enabled": enabled,
            "emailVerified": enabled,
            "credentials": [
                {"type": "password", "value": password, "temporary": temporary_password}
            ],
        }
        if tenant_id is not None:
            payload["attributes"] = {"tenant_id": [str(tenant_id)]}

        response = await self._request("POST", "/users", json=payload)
        if response.status_code == 409:
            raise ConflictError("Email already registered in identity provider")
        if response.status_code != 201:
            logger.error("keycloak_create_user_failed", status=response.status_code)
            raise IdentityProviderError("Failed to create user in Keycloak")

        user_id = response.headers["Location"].rstrip("/").rsplit("/", 1)[-1]

        try:
            await self._assign_realm_role(user_id, realm_role)
        except Exception:
            # No dejar usuarios sin rol: revertir la creación.
            await self.delete_user(user_id)
            raise
        return user_id

    async def _assign_realm_role(self, user_id: str, role_name: str) -> None:
        role_response = await self._request("GET", f"/roles/{role_name}")
        if role_response.status_code != 200:
            raise IdentityProviderError(f"Realm role '{role_name}' not found")
        assign_response = await self._request(
            "POST", f"/users/{user_id}/role-mappings/realm", json=[role_response.json()]
        )
        if assign_response.status_code not in (200, 204):
            raise IdentityProviderError("Failed to assign realm role")

    async def set_user_enabled(self, user_id: str, enabled: bool) -> None:
        response = await self._request("PUT", f"/users/{user_id}", json={"enabled": enabled})
        if response.status_code not in (200, 204):
            raise IdentityProviderError("Failed to update user status in Keycloak")

    async def verify_email(self, user_id: str) -> None:
        """Habilita la cuenta y marca el correo verificado tras canjear el
        enlace de verificación (ver `UserService.verify_email`)."""
        response = await self._request(
            "PUT", f"/users/{user_id}", json={"enabled": True, "emailVerified": True}
        )
        if response.status_code not in (200, 204):
            raise IdentityProviderError("Failed to verify email in Keycloak")

    async def update_profile(
        self, user_id: str, *, email: str, first_name: str, last_name: str
    ) -> None:
        response = await self._request(
            "PUT",
            f"/users/{user_id}",
            json={
                "email": email,
                "username": email,
                "firstName": first_name,
                "lastName": last_name,
            },
        )
        if response.status_code == 409:
            raise ConflictError("Email already registered in identity provider")
        if response.status_code not in (200, 204):
            raise IdentityProviderError("Failed to update user profile in Keycloak")

    async def update_realm_role(self, user_id: str, *, old_role: str, new_role: str) -> None:
        """Reemplaza el realm role: quita el anterior y asigna el nuevo."""
        old_role_response = await self._request("GET", f"/roles/{old_role}")
        if old_role_response.status_code == 200:
            remove_response = await self._request(
                "DELETE",
                f"/users/{user_id}/role-mappings/realm",
                json=[old_role_response.json()],
            )
            if remove_response.status_code not in (200, 204):
                raise IdentityProviderError("Failed to remove previous realm role")
        await self._assign_realm_role(user_id, new_role)

    async def reset_password(self, user_id: str, password: str, temporary: bool) -> None:
        response = await self._request(
            "PUT",
            f"/users/{user_id}/reset-password",
            json={"type": "password", "value": password, "temporary": temporary},
        )
        if response.status_code not in (200, 204):
            raise IdentityProviderError("Failed to reset password in Keycloak")

    async def delete_user(self, user_id: str) -> None:
        response = await self._request("DELETE", f"/users/{user_id}")
        if response.status_code not in (200, 204, 404):
            raise IdentityProviderError("Failed to delete user in Keycloak")

    async def verify_password(self, username: str, password: str) -> bool:
        """Valida credenciales vía ROPC contra el client público, sin admin
        token — usado para confirmar la contraseña actual antes de un cambio
        de contraseña self-service."""
        token_url = f"{self._base_url}/realms/{self._realm}/protocol/openid-connect/token"
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.post(
                    token_url,
                    data={
                        "grant_type": "password",
                        "client_id": self._public_client_id,
                        "username": username,
                        "password": password,
                    },
                )
        except httpx.HTTPError as exc:
            logger.error("keycloak_verify_password_failed", error=str(exc))
            raise IdentityProviderError("Keycloak token request failed") from exc
        return response.status_code == 200

    async def get_user_by_username(self, username: str) -> dict[str, Any] | None:
        response = await self._request(
            "GET", "/users", params={"username": username, "exact": "true"}
        )
        if response.status_code != 200:
            raise IdentityProviderError("Failed to query users in Keycloak")
        users: list[dict[str, Any]] = response.json()
        return users[0] if users else None


@lru_cache
def get_keycloak_admin() -> KeycloakAdminClient:
    settings = get_settings()
    return KeycloakAdminClient(
        base_url=settings.keycloak_server_url,
        realm=settings.keycloak_realm,
        client_id=settings.keycloak_admin_client_id,
        client_secret=settings.keycloak_admin_client_secret,
        public_client_id=settings.keycloak_public_client_id,
    )
