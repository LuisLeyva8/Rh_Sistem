from datetime import datetime
from enum import StrEnum
from uuid import UUID, uuid4

from sqlalchemy import DateTime, Index, Integer, Text, func
from sqlalchemy import Enum as SAEnum
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class AuditActorType(StrEnum):
    USER = "user"  # personal autenticado vía Keycloak (staff o super_admin)
    CANDIDATE = "candidate"  # candidato con JWT propio del portal
    ANONYMOUS = "anonymous"  # request mutante sin credenciales válidas


class AuditLog(Base):
    """Bitácora append-only de requests mutantes (hardening, Fase 11).

    La escribe el middleware de auditoría con `app.bypass_rls` (es el único
    camino de escritura: la política INSERT solo acepta bypass). El tenant
    consulta sus filas vía RLS; las operaciones de plataforma quedan con
    `tenant_id NULL` y solo las ve el super_admin.
    """

    __tablename__ = "audit_log"
    __table_args__ = (Index("ix_audit_log_tenant_created", "tenant_id", "created_at"),)

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True))

    actor_type: Mapped[AuditActorType] = mapped_column(
        SAEnum(
            AuditActorType,
            name="audit_actor_type",
            values_callable=lambda e: [m.value for m in e],
        )
    )
    # UUID de Keycloak (sub) o del candidato; texto para no acoplar formatos.
    actor_id: Mapped[str | None] = mapped_column(Text)
    actor_email: Mapped[str | None] = mapped_column(Text)

    method: Mapped[str] = mapped_column(Text)
    path: Mapped[str] = mapped_column(Text)
    status_code: Mapped[int] = mapped_column(Integer)
    ip: Mapped[str | None] = mapped_column(Text)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
