"""Hardening (Fase 11): firma de archivos, rate limiting, headers, secretos."""
from typing import Any

import pytest
from fastapi import Request
from httpx import AsyncClient

from app.core.config import Settings, get_settings
from app.core.ratelimit import RateLimitExceededError, rate_limit
from app.core.uploads import FileSignatureMismatchError, validate_file_signature

# ---------------------------------------------------------------------- #
# Firma de archivos (magic bytes)
# ---------------------------------------------------------------------- #


def test_pdf_signature_accepted() -> None:
    validate_file_signature("application/pdf", b"%PDF-1.7 resto del archivo")


def test_exe_renamed_to_pdf_rejected() -> None:
    with pytest.raises(FileSignatureMismatchError):
        validate_file_signature("application/pdf", b"MZ\x90\x00binario ejecutable")


def test_png_and_jpeg_signatures() -> None:
    validate_file_signature("image/png", b"\x89PNG\r\n\x1a\n...")
    validate_file_signature("image/jpeg", b"\xff\xd8\xff\xe0...")
    with pytest.raises(FileSignatureMismatchError):
        validate_file_signature("image/png", b"\xff\xd8no soy png")


def test_unknown_content_type_not_validated() -> None:
    # La whitelist de cada endpoint decide; aquí solo firmas conocidas.
    validate_file_signature("text/plain", b"cualquier cosa")


# ---------------------------------------------------------------------- #
# Rate limiting
# ---------------------------------------------------------------------- #


class FakeRedis:
    def __init__(self) -> None:
        self.counts: dict[str, int] = {}

    async def incr(self, key: str) -> int:
        self.counts[key] = self.counts.get(key, 0) + 1
        return self.counts[key]

    async def expire(self, key: str, ttl: int) -> None:
        pass


def _request(
    client_ip: str = "9.9.9.9", headers: list[tuple[bytes, bytes]] | None = None
) -> Request:
    scope: dict[str, Any] = {
        "type": "http",
        "method": "POST",
        "path": "/api/v1/candidate-portal/exchange",
        "headers": headers or [],
        "query_string": b"",
        "client": (client_ip, 1234),
    }
    return Request(scope)


async def test_rate_limit_blocks_after_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = FakeRedis()
    monkeypatch.setattr("app.core.ratelimit.get_redis", lambda: fake)
    monkeypatch.setattr(get_settings(), "rate_limit_enabled", True)
    dependency = rate_limit("test-scope", limit=3, window_seconds=3600)

    for _ in range(3):
        await dependency(_request())
    with pytest.raises(RateLimitExceededError):
        await dependency(_request())
    # Otra IP no comparte contador.
    await dependency(_request(client_ip="8.8.8.8"))


async def test_rate_limit_fails_open_without_redis(monkeypatch: pytest.MonkeyPatch) -> None:
    def _broken_redis() -> Any:
        raise ConnectionError("redis down")

    monkeypatch.setattr("app.core.ratelimit.get_redis", _broken_redis)
    monkeypatch.setattr(get_settings(), "rate_limit_enabled", True)
    dependency = rate_limit("test-scope", limit=1, window_seconds=60)

    await dependency(_request())
    await dependency(_request())  # sin Redis no bloquea (fail-open)


async def test_rate_limit_disabled_flag(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "rate_limit_enabled", False)
    dependency = rate_limit("test-scope", limit=1, window_seconds=60)
    for _ in range(5):
        await dependency(_request())


# ---------------------------------------------------------------------- #
# Headers de seguridad
# ---------------------------------------------------------------------- #


async def test_security_headers_present(client: AsyncClient) -> None:
    response = await client.get("/health")
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "no-referrer"
    assert response.headers["cache-control"] == "no-store"


# ---------------------------------------------------------------------- #
# Secretos default fuera de dev
# ---------------------------------------------------------------------- #


def test_default_secrets_detected() -> None:
    settings = Settings(_env_file=None)
    leaked = settings.default_secrets_in_use()
    assert "candidate_jwt_secret" in leaked
    assert "keycloak_admin_client_secret" in leaked
    assert "s3_secret_key" in leaked


def test_rotated_secrets_pass() -> None:
    settings = Settings(
        _env_file=None,
        candidate_jwt_secret="prod-secret",
        keycloak_admin_client_secret="prod-secret",
        s3_secret_key="prod-secret",
    )
    assert settings.default_secrets_in_use() == []
