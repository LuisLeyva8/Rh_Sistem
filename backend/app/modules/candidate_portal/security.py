"""JWT propio del candidato (HS256, firmado por el backend, fuera de
Keycloak). Se obtiene canjeando el enlace mágico y dura pocos minutos; la
revocación real vive en `candidate_access_token` (se re-verifica en cada
request del portal).
"""
from collections.abc import AsyncIterator
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Annotated
from uuid import UUID

import jwt
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import AuditActor, set_audit_actor
from app.core.config import get_settings
from app.core.exceptions import UnauthorizedError
from app.db.session import get_sessionmaker
from app.modules.audit.models import AuditActorType
from app.modules.candidate_portal.models import TokenPurpose

_ISSUER = "rh-connect-backend"
_AUDIENCE = "rh-connect-candidate-portal"

_bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class CandidateAuth:
    candidate_id: UUID
    tenant_id: UUID
    token_id: UUID
    resource_id: UUID | None
    purpose: TokenPurpose


def issue_candidate_jwt(
    *,
    candidate_id: UUID,
    tenant_id: UUID,
    token_id: UUID,
    resource_id: UUID | None,
    purpose: TokenPurpose,
) -> tuple[str, int]:
    """Devuelve (jwt, segundos de vigencia)."""
    settings = get_settings()
    ttl_seconds = settings.candidate_jwt_ttl_minutes * 60
    now = datetime.now(UTC)
    payload = {
        "sub": str(candidate_id),
        "tenant_id": str(tenant_id),
        "token_id": str(token_id),
        "resource_id": str(resource_id) if resource_id else None,
        "purpose": purpose.value,
        "iss": _ISSUER,
        "aud": _AUDIENCE,
        "iat": now,
        "exp": now + timedelta(seconds=ttl_seconds),
    }
    encoded = jwt.encode(payload, settings.candidate_jwt_secret, algorithm="HS256")
    return encoded, ttl_seconds


def decode_candidate_jwt(token: str) -> CandidateAuth:
    try:
        payload = jwt.decode(
            token,
            get_settings().candidate_jwt_secret,
            algorithms=["HS256"],
            issuer=_ISSUER,
            audience=_AUDIENCE,
        )
    except jwt.PyJWTError as exc:
        raise UnauthorizedError("Invalid or expired portal token") from exc
    try:
        return CandidateAuth(
            candidate_id=UUID(payload["sub"]),
            tenant_id=UUID(payload["tenant_id"]),
            token_id=UUID(payload["token_id"]),
            resource_id=UUID(payload["resource_id"]) if payload.get("resource_id") else None,
            purpose=TokenPurpose(payload["purpose"]),
        )
    except (KeyError, ValueError) as exc:
        raise UnauthorizedError("Malformed portal token") from exc


async def get_candidate_auth(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer_scheme)],
) -> CandidateAuth:
    if credentials is None or not credentials.credentials:
        raise UnauthorizedError("Missing bearer token")
    auth = decode_candidate_jwt(credentials.credentials)
    # Actor para el middleware de auditoría (Fase 11).
    set_audit_actor(
        request,
        AuditActor(
            actor_type=AuditActorType.CANDIDATE,
            actor_id=str(auth.candidate_id),
            actor_email=None,
            tenant_id=auth.tenant_id,
        ),
    )
    return auth


CurrentCandidate = Annotated[CandidateAuth, Depends(get_candidate_auth)]


async def get_portal_session(auth: CurrentCandidate) -> AsyncIterator[AsyncSession]:
    """Sesión con el GUC `app.current_tenant` tomado del JWT del candidato:
    mismas garantías RLS que un request del personal del tenant."""
    async with get_sessionmaker()() as session, session.begin():
        await session.execute(
            text("SELECT set_config('app.current_tenant', :tenant_id, true)"),
            {"tenant_id": str(auth.tenant_id)},
        )
        yield session


PortalSession = Annotated[AsyncSession, Depends(get_portal_session)]
