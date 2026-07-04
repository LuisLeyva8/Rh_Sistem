from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, Index, Integer, Numeric, Text, UniqueConstraint
from sqlalchemy import Enum as SAEnum
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin


class InterviewKind(StrEnum):
    HR = "hr"
    TECHNICAL = "technical"


class InterviewStatus(StrEnum):
    SCHEDULED = "scheduled"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    NO_SHOW = "no_show"


class MeetingProvider(StrEnum):
    """Dónde ocurre la entrevista remota. El enlace lo pega quien agenda
    (crear la reunión vía API de cada proveedor exige OAuth por tenant:
    deuda diferida; el campo ya distingue el proveedor)."""

    GOOGLE_MEET = "google_meet"
    TEAMS = "teams"
    ZOOM = "zoom"
    OTHER = "other"


class Recommendation(StrEnum):
    STRONG_YES = "strong_yes"
    YES = "yes"
    NEUTRAL = "neutral"
    NO = "no"
    STRONG_NO = "strong_no"


def _enum(enum_cls: type[StrEnum], name: str) -> SAEnum:
    return SAEnum(enum_cls, name=name, values_callable=lambda e: [m.value for m in e])


class Interview(TimestampMixin, Base):
    """Entrevista agendada de un candidato con un miembro del tenant. Aquí
    se activa el rol `interviewer`: ve sus entrevistas y captura su
    evaluación, sin acceso al resto del expediente."""

    __tablename__ = "interview"
    __table_args__ = (
        Index("ix_interview_tenant_candidate", "tenant_id", "candidate_id"),
        Index("ix_interview_tenant_interviewer", "tenant_id", "interviewer_id"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(ForeignKey("tenant.id", ondelete="RESTRICT"))
    candidate_id: Mapped[UUID] = mapped_column(
        ForeignKey("candidate.id", ondelete="CASCADE"), index=True
    )
    vacancy_id: Mapped[UUID] = mapped_column(ForeignKey("vacancy.id", ondelete="RESTRICT"))
    interviewer_id: Mapped[UUID] = mapped_column(ForeignKey("app_user.id", ondelete="RESTRICT"))
    scheduled_by: Mapped[UUID | None] = mapped_column(
        ForeignKey("app_user.id", ondelete="SET NULL")
    )

    kind: Mapped[InterviewKind] = mapped_column(_enum(InterviewKind, "interview_kind"))
    status: Mapped[InterviewStatus] = mapped_column(
        _enum(InterviewStatus, "interview_status"),
        default=InterviewStatus.SCHEDULED,
        server_default="scheduled",
    )
    scheduled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    duration_minutes: Mapped[int] = mapped_column(Integer, default=60, server_default="60")

    meeting_provider: Mapped[MeetingProvider | None] = mapped_column(
        _enum(MeetingProvider, "meeting_provider")
    )
    meeting_url: Mapped[str | None] = mapped_column(Text)
    # Sala/dirección para entrevistas presenciales.
    location: Mapped[str | None] = mapped_column(Text)
    notes: Mapped[str | None] = mapped_column(Text)


class InterviewEvaluation(TimestampMixin, Base):
    """Captura estructurada del entrevistador: criterios 1-5 + recomendación.
    Una evaluación por evaluador por entrevista."""

    __tablename__ = "interview_evaluation"
    __table_args__ = (
        UniqueConstraint(
            "interview_id", "evaluator_id", name="uq_interview_evaluation_evaluator"
        ),
        Index("ix_interview_evaluation_tenant_interview", "tenant_id", "interview_id"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(ForeignKey("tenant.id", ondelete="RESTRICT"))
    interview_id: Mapped[UUID] = mapped_column(
        ForeignKey("interview.id", ondelete="CASCADE"), index=True
    )
    evaluator_id: Mapped[UUID] = mapped_column(ForeignKey("app_user.id", ondelete="RESTRICT"))

    # {criterio: puntaje 1-5}; los criterios los define quien evalúa.
    scores: Mapped[dict[str, Any]] = mapped_column(JSONB)
    # Promedio de criterios normalizado 0-100 (comparable con psicométrico
    # y examen técnico en ranking y workflow).
    overall_score: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    recommendation: Mapped[Recommendation] = mapped_column(
        _enum(Recommendation, "interview_recommendation")
    )
    strengths: Mapped[str | None] = mapped_column(Text)
    weaknesses: Mapped[str | None] = mapped_column(Text)
    comments: Mapped[str | None] = mapped_column(Text)
