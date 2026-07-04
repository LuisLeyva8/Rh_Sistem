import os
import time
from collections.abc import AsyncIterator, Callable
from typing import Any

# Antes de que cualquier import de la app cachee Settings: la suite corre con
# auditoría y rate limiting apagados (los tests dedicados los reactivan
# parcheando la instancia cacheada de Settings).
os.environ.setdefault("AUDIT_ENABLED", "false")
os.environ.setdefault("RATE_LIMIT_ENABLED", "false")

import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.asymmetric.rsa import RSAPrivateKey
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

TEST_ISSUER = "http://localhost:8081/realms/rh-connect"
TEST_AUDIENCE = "rh-connect-api"
TEST_KID = "test-key"

TokenFactory = Callable[..., str]


@pytest.fixture(scope="session")
def rsa_private_key() -> RSAPrivateKey:
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


@pytest.fixture(scope="session")
def private_pem(rsa_private_key: RSAPrivateKey) -> bytes:
    return rsa_private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )


@pytest.fixture
def extra_overrides() -> dict[Any, Any]:
    """Overrides adicionales de dependencias; los tests de integración lo
    redefinen para inyectar sesión de BD de prueba y Keycloak falso."""
    return {}


@pytest.fixture
def app(rsa_private_key: RSAPrivateKey, extra_overrides: dict[Any, Any]) -> FastAPI:
    from app.core.security.keycloak import KeycloakTokenValidator, get_token_validator
    from app.main import create_app

    application = create_app()

    validator = KeycloakTokenValidator(
        jwks_url="http://unused/jwks",
        issuer=TEST_ISSUER,
        audience=TEST_AUDIENCE,
    )
    # Precarga la clave pública de prueba: nunca se llama al JWKS real.
    validator._keys[TEST_KID] = rsa_private_key.public_key()

    application.dependency_overrides[get_token_validator] = lambda: validator
    application.dependency_overrides.update(extra_overrides)
    return application


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[AsyncClient]:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as http_client:
        yield http_client


@pytest.fixture
def make_token(private_pem: bytes) -> TokenFactory:
    def _make_token(
        *,
        roles: list[str] | None = None,
        tenant_id: str | None = None,
        expires_in: int = 300,
        sub: str = "11111111-1111-1111-1111-111111111111",
        **extra_claims: Any,
    ) -> str:
        now = int(time.time())
        payload: dict[str, Any] = {
            "sub": sub,
            "iat": now,
            "exp": now + expires_in,
            "iss": TEST_ISSUER,
            "aud": TEST_AUDIENCE,
            "preferred_username": "testuser",
            "email": "test@example.com",
            "name": "Test User",
            "realm_access": {"roles": roles or []},
            **extra_claims,
        }
        if tenant_id is not None:
            payload["tenant_id"] = tenant_id
        return jwt.encode(payload, private_pem, algorithm="RS256", headers={"kid": TEST_KID})

    return _make_token
