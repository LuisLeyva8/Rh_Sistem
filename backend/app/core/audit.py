"""Middleware de auditoría (hardening, Fase 11).

Registra cada request mutante (POST/PUT/PATCH/DELETE bajo /api/) en la tabla
`audit_log`. El actor lo depositan las dependencias de autenticación en
`request.state.audit_actor` — el middleware no re-verifica tokens; si nadie
lo depositó, el request quedó sin credenciales válidas y se registra como
`anonymous`. Un fallo al escribir la bitácora nunca tumba la respuesta.
"""
from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

import structlog
from fastapi import FastAPI, Request, Response
from sqlalchemy import text

from app.core.config import get_settings
from app.modules.audit.models import AuditActorType, AuditLog

logger = structlog.get_logger(__name__)

_AUDITED_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})


@dataclass(frozen=True)
class AuditActor:
    actor_type: AuditActorType
    actor_id: str | None
    actor_email: str | None
    tenant_id: UUID | None


def set_audit_actor(request: Request, actor: AuditActor) -> None:
    request.state.audit_actor = actor


def _client_ip(request: Request) -> str | None:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else None


async def _write_entry(request: Request, status_code: int) -> None:
    # Import local para no crear ciclo app.core ↔ app.db en el arranque.
    from app.db.session import get_sessionmaker

    actor: AuditActor | None = getattr(request.state, "audit_actor", None)
    entry = AuditLog(
        tenant_id=actor.tenant_id if actor else None,
        actor_type=actor.actor_type if actor else AuditActorType.ANONYMOUS,
        actor_id=actor.actor_id if actor else None,
        actor_email=actor.actor_email if actor else None,
        method=request.method,
        path=request.url.path,
        status_code=status_code,
        ip=_client_ip(request),
    )
    async with get_sessionmaker()() as session, session.begin():
        # La política INSERT de audit_log solo acepta bypass: este middleware
        # es el único camino de escritura (bitácora append-only).
        await session.execute(text("SELECT set_config('app.bypass_rls', 'on', true)"))
        session.add(entry)


def register_audit_middleware(app: FastAPI) -> None:
    @app.middleware("http")
    async def audit_middleware(request: Request, call_next) -> Response:  # type: ignore[no-untyped-def]
        response: Response = await call_next(request)
        if (
            get_settings().audit_enabled
            and request.method in _AUDITED_METHODS
            and request.url.path.startswith("/api/")
        ):
            try:
                await _write_entry(request, response.status_code)
            except Exception:  # noqa: BLE001 - la auditoría no rompe respuestas
                logger.exception("audit_write_failed", path=request.url.path)
        return response
