"""Generación y verificación de tokens de acceso del candidato.

El token en claro es `secrets.token_urlsafe(32)`; en BD solo se guarda su
SHA-256. El enlace mágico es `{candidate_portal_base_url}/{token}`.
"""
import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.modules.candidate_portal.models import CandidateAccessToken, TokenPurpose


def hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def build_magic_link(raw_token: str) -> str:
    return f"{get_settings().candidate_portal_base_url.rstrip('/')}/{raw_token}"


class TokenRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(
        self,
        *,
        tenant_id: UUID,
        candidate_id: UUID,
        purpose: TokenPurpose,
        resource_id: UUID | None,
        expires_in_days: int,
        created_by: UUID | None,
    ) -> tuple[CandidateAccessToken, str]:
        """Crea el token y devuelve (fila, token en claro). El token en
        claro no vuelve a estar disponible después de esta llamada."""
        raw_token = secrets.token_urlsafe(32)
        token = CandidateAccessToken(
            tenant_id=tenant_id,
            candidate_id=candidate_id,
            purpose=purpose,
            resource_id=resource_id,
            token_hash=hash_token(raw_token),
            expires_at=datetime.now(UTC) + timedelta(days=expires_in_days),
            created_by=created_by,
        )
        self._session.add(token)
        await self._session.flush()
        await self._session.refresh(token)
        return token, raw_token

    async def get_by_raw_token(self, raw_token: str) -> CandidateAccessToken | None:
        result = await self._session.scalars(
            select(CandidateAccessToken).where(
                CandidateAccessToken.token_hash == hash_token(raw_token)
            )
        )
        return result.first()

    async def get(self, tenant_id: UUID, token_id: UUID) -> CandidateAccessToken | None:
        result = await self._session.scalars(
            select(CandidateAccessToken).where(
                CandidateAccessToken.id == token_id,
                CandidateAccessToken.tenant_id == tenant_id,
            )
        )
        return result.first()

    async def revoke_for_resource(self, tenant_id: UUID, resource_id: UUID) -> int:
        """Revoca todos los tokens vigentes de un recurso (ej. al cancelar
        una aplicación). Devuelve cuántos revocó."""
        result = await self._session.scalars(
            select(CandidateAccessToken).where(
                CandidateAccessToken.tenant_id == tenant_id,
                CandidateAccessToken.resource_id == resource_id,
                CandidateAccessToken.revoked_at.is_(None),
            )
        )
        tokens = list(result)
        now = datetime.now(UTC)
        for token in tokens:
            token.revoked_at = now
        await self._session.flush()
        return len(tokens)


def is_token_valid(token: CandidateAccessToken) -> bool:
    return token.revoked_at is None and token.expires_at > datetime.now(UTC)
