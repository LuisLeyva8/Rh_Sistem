from datetime import datetime
from enum import StrEnum
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, Text, func
from sqlalchemy import Enum as SAEnum
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class TokenPurpose(StrEnum):
    """Para qué habilita el enlace mágico. Extensible en fases futuras
    (subida de documentos, agenda de entrevista...)."""

    PSYCHOMETRIC_TEST = "psychometric_test"
    TECHNICAL_EXAM = "technical_exam"


def _enum(enum_cls: type[StrEnum], name: str) -> SAEnum:
    return SAEnum(enum_cls, name=name, values_callable=lambda e: [m.value for m in e])


class CandidateAccessToken(Base):
    """Acceso del candidato por enlace mágico, FUERA de Keycloak (decisión
    de arquitectura). En BD solo vive el hash SHA-256 del token; el token en
    claro se muestra una única vez al asignarlo. El enlace se canjea por un
    JWT corto firmado por el backend; revocar la fila corta el acceso."""

    __tablename__ = "candidate_access_token"

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(ForeignKey("tenant.id", ondelete="RESTRICT"))
    candidate_id: Mapped[UUID] = mapped_column(
        ForeignKey("candidate.id", ondelete="CASCADE"), index=True
    )
    created_by: Mapped[UUID | None] = mapped_column(
        ForeignKey("app_user.id", ondelete="SET NULL")
    )

    purpose: Mapped[TokenPurpose] = mapped_column(_enum(TokenPurpose, "token_purpose"))
    # Recurso que habilita el token (ej. psychometric_result.id).
    resource_id: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True))

    token_hash: Mapped[str] = mapped_column(Text, unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
