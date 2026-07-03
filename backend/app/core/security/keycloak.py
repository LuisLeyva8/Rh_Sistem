import asyncio
import time
from enum import StrEnum
from functools import lru_cache
from typing import Any
from uuid import UUID

import httpx
import jwt
import structlog
from jwt import PyJWK
from pydantic import BaseModel, ConfigDict

from app.core.config import get_settings
from app.core.exceptions import UnauthorizedError

logger = structlog.get_logger(__name__)

_JWKS_REFRESH_COOLDOWN_SECONDS = 10.0


class Role(StrEnum):
    SUPER_ADMIN = "super_admin"
    TENANT_ADMIN = "tenant_admin"
    RH = "rh"
    INTERVIEWER = "interviewer"


_VALID_ROLE_VALUES = {role.value for role in Role}


class AuthenticatedUser(BaseModel):
    """Identidad extraída de un JWT de Keycloak válido."""

    model_config = ConfigDict(frozen=True)

    sub: str
    username: str | None = None
    email: str | None = None
    full_name: str | None = None
    roles: frozenset[Role]
    tenant_id: UUID | None = None

    def has_role(self, *roles: Role) -> bool:
        return bool(self.roles.intersection(roles))


class KeycloakTokenValidator:
    """Valida JWTs contra el JWKS del realm de Keycloak.

    Cachea las claves públicas por `kid` y refresca bajo demanda (con
    cooldown) cuando llega un token firmado con una clave desconocida —
    cubre la rotación de claves sin reiniciar el servicio.
    """

    def __init__(self, jwks_url: str, issuer: str, audience: str) -> None:
        self._jwks_url = jwks_url
        self._issuer = issuer
        self._audience = audience
        self._keys: dict[str, Any] = {}
        self._lock = asyncio.Lock()
        self._last_refresh = 0.0

    async def _refresh_jwks(self) -> None:
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.get(self._jwks_url)
            response.raise_for_status()
        payload = response.json()
        self._keys = {
            key_data["kid"]: PyJWK(key_data).key
            for key_data in payload.get("keys", [])
            if key_data.get("use", "sig") == "sig" and "kid" in key_data
        }
        self._last_refresh = time.monotonic()
        logger.info("jwks_refreshed", key_count=len(self._keys))

    async def _get_signing_key(self, kid: str) -> Any:
        if kid not in self._keys:
            async with self._lock:
                if (
                    kid not in self._keys
                    and time.monotonic() - self._last_refresh > _JWKS_REFRESH_COOLDOWN_SECONDS
                ):
                    try:
                        await self._refresh_jwks()
                    except httpx.HTTPError as exc:
                        logger.error("jwks_fetch_failed", error=str(exc))
                        raise UnauthorizedError("Unable to verify token") from exc
        key = self._keys.get(kid)
        if key is None:
            raise UnauthorizedError("Unknown signing key")
        return key

    async def validate(self, token: str) -> AuthenticatedUser:
        try:
            header = jwt.get_unverified_header(token)
        except jwt.PyJWTError as exc:
            raise UnauthorizedError("Invalid token") from exc

        key = await self._get_signing_key(header.get("kid", ""))

        try:
            payload: dict[str, Any] = jwt.decode(
                token,
                key=key,
                algorithms=["RS256"],
                audience=self._audience,
                issuer=self._issuer,
                options={"require": ["exp", "iat", "sub"]},
            )
        except jwt.ExpiredSignatureError as exc:
            raise UnauthorizedError("Token expired") from exc
        except jwt.PyJWTError as exc:
            raise UnauthorizedError("Invalid token") from exc

        realm_roles: list[str] = payload.get("realm_access", {}).get("roles", [])
        roles = frozenset(Role(r) for r in realm_roles if r in _VALID_ROLE_VALUES)

        tenant_id: UUID | None = None
        raw_tenant = payload.get("tenant_id")
        if raw_tenant:
            try:
                tenant_id = UUID(raw_tenant)
            except ValueError as exc:
                raise UnauthorizedError("Invalid tenant claim") from exc

        return AuthenticatedUser(
            sub=payload["sub"],
            username=payload.get("preferred_username"),
            email=payload.get("email"),
            full_name=payload.get("name"),
            roles=roles,
            tenant_id=tenant_id,
        )


@lru_cache
def get_token_validator() -> KeycloakTokenValidator:
    settings = get_settings()
    return KeycloakTokenValidator(
        jwks_url=settings.keycloak_jwks_url,
        issuer=settings.keycloak_issuer,
        audience=settings.keycloak_audience,
    )
