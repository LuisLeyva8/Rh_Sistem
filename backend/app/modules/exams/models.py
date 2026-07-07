from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, Index, Integer, Numeric, Text
from sqlalchemy import Enum as SAEnum
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin


class ExamStatus(StrEnum):
    GENERATING = "generating"
    READY = "ready"
    FAILED = "failed"
    ARCHIVED = "archived"


class ExamSource(StrEnum):
    AI = "ai"
    MANUAL = "manual"


class ExamResultStatus(StrEnum):
    PENDING = "pending"
    # Enviado por el candidato; hay abiertas esperando calificación IA.
    SUBMITTED = "submitted"
    # MC + abiertas IA ya calificadas; quedan abiertas de calificación humana.
    PENDING_REVIEW = "pending_review"
    GRADED = "graded"
    CANCELLED = "cancelled"


def _enum(enum_cls: type[StrEnum], name: str) -> SAEnum:
    return SAEnum(enum_cls, name=name, values_callable=lambda e: [m.value for m in e])


class TechnicalExam(TimestampMixin, Base):
    """Examen técnico generado por IA para una vacante. Las preguntas
    (JSONB, validadas por questions.py) incluyen respuestas correctas y
    guías de calificación: solo RH las ve completas."""

    __tablename__ = "technical_exam"
    __table_args__ = (Index("ix_technical_exam_tenant_vacancy", "tenant_id", "vacancy_id"),)

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(ForeignKey("tenant.id", ondelete="RESTRICT"))
    vacancy_id: Mapped[UUID] = mapped_column(ForeignKey("vacancy.id", ondelete="CASCADE"))
    created_by: Mapped[UUID | None] = mapped_column(
        ForeignKey("app_user.id", ondelete="SET NULL")
    )

    title: Mapped[str] = mapped_column(Text)
    description: Mapped[str | None] = mapped_column(Text)
    question_count: Mapped[int] = mapped_column(Integer)
    time_limit_minutes: Mapped[int | None] = mapped_column(Integer)

    status: Mapped[ExamStatus] = mapped_column(
        _enum(ExamStatus, "technical_exam_status"),
        default=ExamStatus.GENERATING,
        server_default="generating",
    )
    source: Mapped[ExamSource] = mapped_column(
        _enum(ExamSource, "technical_exam_source"),
        default=ExamSource.AI,
        server_default="ai",
    )
    questions: Mapped[list[dict[str, Any]] | None] = mapped_column(JSONB)
    # Trazabilidad de la generación (modelo, versión de prompt, error).
    generation_model: Mapped[str | None] = mapped_column(Text)
    generation_prompt_version: Mapped[str | None] = mapped_column(Text)
    generation_error: Mapped[str | None] = mapped_column(Text)


class ExamResult(TimestampMixin, Base):
    """Aplicación del examen a un candidato, con snapshot inmutable de las
    preguntas al asignar."""

    __tablename__ = "exam_result"
    __table_args__ = (Index("ix_exam_result_tenant_candidate", "tenant_id", "candidate_id"),)

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(ForeignKey("tenant.id", ondelete="RESTRICT"))
    candidate_id: Mapped[UUID] = mapped_column(
        ForeignKey("candidate.id", ondelete="CASCADE"), index=True
    )
    exam_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("technical_exam.id", ondelete="SET NULL")
    )
    assigned_by: Mapped[UUID | None] = mapped_column(
        ForeignKey("app_user.id", ondelete="SET NULL")
    )

    exam_title: Mapped[str] = mapped_column(Text)
    time_limit_minutes: Mapped[int | None] = mapped_column(Integer)
    questions_snapshot: Mapped[list[dict[str, Any]]] = mapped_column(JSONB)

    status: Mapped[ExamResultStatus] = mapped_column(
        _enum(ExamResultStatus, "exam_result_status"),
        default=ExamResultStatus.PENDING,
        server_default="pending",
    )
    # Examen aplicado en papel: escaneo en el bucket `proctoring-evidence`;
    # el OCR (Fase 10) extrae las respuestas y dispara la calificación.
    scan_object_key: Mapped[str | None] = mapped_column(Text)
    answers: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    # Score normalizado 0-100 (MC determinista + abiertas calificadas por IA).
    score: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    # Detalle por pregunta: puntos obtenidos y feedback de la IA en abiertas.
    grading_detail: Mapped[list[dict[str, Any]] | None] = mapped_column(JSONB)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    graded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
