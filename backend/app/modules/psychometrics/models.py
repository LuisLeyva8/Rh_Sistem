from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, Numeric, Text
from sqlalchemy import Enum as SAEnum
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin


class ResultStatus(StrEnum):
    PENDING = "pending"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


def _enum(enum_cls: type[StrEnum], name: str) -> SAEnum:
    return SAEnum(enum_cls, name=name, values_callable=lambda e: [m.value for m in e])


class PsychometricTest(TimestampMixin, Base):
    """Prueba psicométrica de la biblioteca.

    `tenant_id IS NULL` = prueba global (la administra super_admin y todos
    los tenants la pueden aplicar); con tenant = personalizada del tenant.
    `questions` es JSONB validado por el schema de scoring.py: opciones con
    puntaje; el score final se normaliza a 0-100."""

    __tablename__ = "psychometric_test"
    __table_args__ = (Index("ix_psychometric_test_tenant_active", "tenant_id", "is_active"),)

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID | None] = mapped_column(ForeignKey("tenant.id", ondelete="RESTRICT"))
    created_by: Mapped[UUID | None] = mapped_column(
        ForeignKey("app_user.id", ondelete="SET NULL")
    )

    name: Mapped[str] = mapped_column(Text)
    description: Mapped[str | None] = mapped_column(Text)
    # Instrucciones que ve el candidato antes de empezar.
    instructions: Mapped[str | None] = mapped_column(Text)
    time_limit_minutes: Mapped[int | None] = mapped_column(Integer)
    questions: Mapped[list[dict[str, Any]]] = mapped_column(JSONB)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")


class PsychometricResult(TimestampMixin, Base):
    """Aplicación de una prueba a un candidato. Congela las preguntas al
    asignar (snapshot): editar la prueba no afecta aplicaciones en curso."""

    __tablename__ = "psychometric_result"
    __table_args__ = (
        Index("ix_psychometric_result_tenant_candidate", "tenant_id", "candidate_id"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(ForeignKey("tenant.id", ondelete="RESTRICT"))
    candidate_id: Mapped[UUID] = mapped_column(
        ForeignKey("candidate.id", ondelete="CASCADE"), index=True
    )
    test_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("psychometric_test.id", ondelete="SET NULL")
    )
    assigned_by: Mapped[UUID | None] = mapped_column(
        ForeignKey("app_user.id", ondelete="SET NULL")
    )

    test_name: Mapped[str] = mapped_column(Text)
    instructions: Mapped[str | None] = mapped_column(Text)
    time_limit_minutes: Mapped[int | None] = mapped_column(Integer)
    questions_snapshot: Mapped[list[dict[str, Any]]] = mapped_column(JSONB)

    status: Mapped[ResultStatus] = mapped_column(
        _enum(ResultStatus, "psychometric_result_status"),
        default=ResultStatus.PENDING,
        server_default="pending",
    )
    answers: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    # Score normalizado 0-100.
    score: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
