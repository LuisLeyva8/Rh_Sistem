"""Aprovisiona en Keycloak, de forma idempotente, los realm roles y los
usuarios de referencia (superadmin, tenantadmin, rh1) descritos en
infra/keycloak/realm-export.json.

Ese archivo solo se importa automáticamente en docker-compose local
(`start-dev --import-realm`). En Railway (o cualquier Keycloak que no
arranque con esa flag) nadie los crea, por lo que app.db.seed los busca,
no los encuentra y omite el pipeline de demo completo.

Usa credenciales del admin bootstrap de Keycloak (master realm, client
admin-cli) en vez del client de servicio de la app: ese client solo tiene
manage-users/view-users (ver realm-export.json), insuficiente para crear
realm roles. Sin `keycloak_bootstrap_admin_username/password` configuradas,
este paso se omite y queda constancia en el log.
"""

from typing import Any

import httpx
import structlog

from app.core.config import get_settings

logger = structlog.get_logger(__name__)

REALM_ROLES = ["super_admin", "tenant_admin", "rh", "interviewer"]


def _demo_users(tenant_id: str) -> list[dict[str, Any]]:
    return [
        {
            "username": "superadmin",
            "email": "superadmin@rh-connect.local",
            "firstName": "Super",
            "lastName": "Admin",
            "realmRole": "super_admin",
            "attributes": None,
        },
        {
            "username": "tenantadmin",
            "email": "tenantadmin@demo.local",
            "firstName": "Tenant",
            "lastName": "Admin",
            "realmRole": "tenant_admin",
            "attributes": {"tenant_id": [tenant_id]},
        },
        {
            "username": "rh1",
            "email": "rh1@demo.local",
            "firstName": "Reclutadora",
            "lastName": "Demo",
            "realmRole": "rh",
            "attributes": {"tenant_id": [tenant_id]},
        },
    ]


class _MasterRealmAdmin:
    """Cliente mínimo contra el master realm de Keycloak, autenticado con
    el admin bootstrap (usuario/contraseña, client admin-cli) en vez de un
    client confidencial: necesario porque crear realm roles requiere más
    permisos de los que tiene el service account de la app."""

    def __init__(self, base_url: str, target_realm: str, username: str, password: str) -> None:
        self._base_url = base_url.rstrip("/")
        self._realm = target_realm
        self._username = username
        self._password = password

    @property
    def _realm_base(self) -> str:
        return f"{self._base_url}/admin/realms/{self._realm}"

    async def _get_token(self, client: httpx.AsyncClient) -> str:
        response = await client.post(
            f"{self._base_url}/realms/master/protocol/openid-connect/token",
            data={
                "grant_type": "password",
                "client_id": "admin-cli",
                "username": self._username,
                "password": self._password,
            },
        )
        response.raise_for_status()
        return str(response.json()["access_token"])

    async def ensure_roles(self, client: httpx.AsyncClient, token: str) -> None:
        headers = {"Authorization": f"Bearer {token}"}
        response = await client.get(f"{self._realm_base}/roles", headers=headers)
        response.raise_for_status()
        existing = {role["name"] for role in response.json()}
        for name in REALM_ROLES:
            if name in existing:
                continue
            create = await client.post(
                f"{self._realm_base}/roles", headers=headers, json={"name": name}
            )
            if create.status_code not in (201, 409):
                raise RuntimeError(
                    f"No se pudo crear el realm role '{name}': {create.status_code} {create.text}"
                )
            logger.info("keycloak_bootstrap_role_created", role=name)

    async def ensure_user(
        self, client: httpx.AsyncClient, token: str, user_def: dict[str, Any], password: str
    ) -> None:
        headers = {"Authorization": f"Bearer {token}"}
        username = user_def["username"]

        existing = await client.get(
            f"{self._realm_base}/users",
            headers=headers,
            params={"username": username, "exact": "true"},
        )
        existing.raise_for_status()
        if existing.json():
            logger.info("keycloak_bootstrap_user_exists", username=username)
            return

        payload: dict[str, Any] = {
            "username": username,
            "email": user_def["email"],
            "firstName": user_def["firstName"],
            "lastName": user_def["lastName"],
            "enabled": True,
            "emailVerified": True,
            "credentials": [{"type": "password", "value": password, "temporary": False}],
        }
        if user_def["attributes"]:
            payload["attributes"] = user_def["attributes"]

        create = await client.post(f"{self._realm_base}/users", headers=headers, json=payload)
        if create.status_code != 201:
            raise RuntimeError(
                f"No se pudo crear el usuario '{username}': {create.status_code} {create.text}"
            )
        user_id = create.headers["Location"].rstrip("/").rsplit("/", 1)[-1]

        role_name = user_def["realmRole"]
        role_response = await client.get(f"{self._realm_base}/roles/{role_name}", headers=headers)
        if role_response.status_code != 200:
            raise RuntimeError(
                f"Realm role '{role_name}' no existe: no se pudo asignar a '{username}'"
            )
        assign = await client.post(
            f"{self._realm_base}/users/{user_id}/role-mappings/realm",
            headers=headers,
            json=[role_response.json()],
        )
        if assign.status_code not in (200, 204):
            raise RuntimeError(f"No se pudo asignar el rol '{role_name}' a '{username}'")

        logger.info("keycloak_bootstrap_user_created", username=username, role=role_name)


async def bootstrap_keycloak(tenant_id: str) -> None:
    settings = get_settings()
    if not settings.keycloak_bootstrap_admin_username or not settings.keycloak_bootstrap_admin_password:
        logger.warning("keycloak_bootstrap_skipped_no_master_credentials")
        return

    admin = _MasterRealmAdmin(
        base_url=settings.keycloak_server_url,
        target_realm=settings.keycloak_realm,
        username=settings.keycloak_bootstrap_admin_username,
        password=settings.keycloak_bootstrap_admin_password,
    )
    async with httpx.AsyncClient(timeout=10.0) as client:
        token = await admin._get_token(client)
        await admin.ensure_roles(client, token)
        for user_def in _demo_users(tenant_id):
            await admin.ensure_user(client, token, user_def, settings.seed_demo_password)

    logger.info("keycloak_bootstrap_done")
