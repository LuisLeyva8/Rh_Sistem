"""Verificación de correo antes de activar un usuario (RH/interviewer/
tenant_admin), mismo patrón que `candidate_portal.tokens`: el token en claro
es `secrets.token_urlsafe(32)`; en BD solo se guarda su SHA-256. El enlace es
`{email_verification_base_url}?token={token}`.
"""
import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.modules.users.models import UserEmailVerificationToken


def hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def build_verification_link(raw_token: str) -> str:
    return f"{get_settings().email_verification_base_url.rstrip('/')}?token={raw_token}"


class EmailVerificationTokenRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(
        self, *, tenant_id: UUID, user_id: UUID
    ) -> tuple[UserEmailVerificationToken, str]:
        """Crea el token y devuelve (fila, token en claro). El token en
        claro no vuelve a estar disponible después de esta llamada."""
        raw_token = secrets.token_urlsafe(32)
        ttl_hours = get_settings().email_verification_ttl_hours
        token = UserEmailVerificationToken(
            tenant_id=tenant_id,
            user_id=user_id,
            token_hash=hash_token(raw_token),
            expires_at=datetime.now(UTC) + timedelta(hours=ttl_hours),
        )
        self._session.add(token)
        await self._session.flush()
        await self._session.refresh(token)
        return token, raw_token

    async def get_by_raw_token(self, raw_token: str) -> UserEmailVerificationToken | None:
        result = await self._session.scalars(
            select(UserEmailVerificationToken).where(
                UserEmailVerificationToken.token_hash == hash_token(raw_token)
            )
        )
        return result.first()


def is_token_valid(token: UserEmailVerificationToken) -> bool:
    return token.used_at is None and token.expires_at > datetime.now(UTC)
