"""Rate limiting por IP sobre Redis (hardening, Fase 11).

Ventana fija: INCR + EXPIRE por (scope, ip, ventana). Se aplica como
dependencia FastAPI en los endpoints públicos del portal del candidato,
que viven fuera de Keycloak y son el blanco natural de fuerza bruta.

Si Redis no responde, el limiter deja pasar (fail-open) y loguea: una caída
de infraestructura no debe tumbar el portal; la defensa es best-effort.
"""
from __future__ import annotations

import time
from collections.abc import Awaitable, Callable

import structlog
from fastapi import Request
from redis.asyncio import Redis

from app.core.config import get_settings
from app.core.exceptions import AppError

logger = structlog.get_logger(__name__)

_redis: Redis | None = None


def get_redis() -> Redis:
    global _redis
    if _redis is None:
        _redis = Redis.from_url(get_settings().redis_url)
    return _redis


async def dispose_redis() -> None:
    global _redis
    if _redis is not None:
        await _redis.aclose()
        _redis = None


class RateLimitExceededError(AppError):
    status_code = 429
    code = "rate_limited"

    def __init__(self, retry_after_seconds: int) -> None:
        super().__init__(
            "Too many requests",
            details={"retry_after_seconds": retry_after_seconds},
        )


def _client_ip(request: Request) -> str:
    # Detrás de un proxy de confianza el primer hop de X-Forwarded-For es el
    # cliente real; en dev (acceso directo) se usa la IP del socket.
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def rate_limit(
    scope: str, *, limit: int, window_seconds: int
) -> Callable[[Request], Awaitable[None]]:
    """Dependencia FastAPI: a lo más `limit` requests por IP por ventana."""

    async def dependency(request: Request) -> None:
        if not get_settings().rate_limit_enabled:
            return
        ip = _client_ip(request)
        window = int(time.time()) // window_seconds
        key = f"ratelimit:{scope}:{ip}:{window}"
        try:
            redis = get_redis()
            count = await redis.incr(key)
            if count == 1:
                await redis.expire(key, window_seconds)
        except Exception:  # noqa: BLE001 - fail-open ante caída de Redis
            logger.warning("rate_limit_unavailable", scope=scope)
            return
        if count > limit:
            logger.warning("rate_limit_exceeded", scope=scope, ip=ip, count=count)
            retry_after = window_seconds - (int(time.time()) % window_seconds)
            raise RateLimitExceededError(retry_after)

    return dependency
