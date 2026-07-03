from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, Index, Numeric, Text, UniqueConstraint, func
from sqlalchemy import Enum as SAEnum
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin
from app.modules.vacancies.models import RecruitmentSource


class CandidateState(StrEnum):
    NEW = "new"
    INVITED = "invited"
    PSYCHOMETRIC_PENDING = "psychometric_pending"
    PSYCHOMETRIC_DONE = "psychometric_done"
    TECHNICAL_EXAM = "technical_exam"
    HR_INTERVIEW = "hr_interview"
    TECHNICAL_INTERVIEW = "technical_interview"
    JOB_OFFER = "job_offer"
    HIRED = "hired"
    REJECTED = "rejected"


class StateTrigger(StrEnum):
    MANUAL = "manual"
    WORKFLOW = "workflow"
    RULE = "rule"
    # Acción del propio candidato (ej. completó un psicométrico por enlace).
    CANDIDATE = "candidate"


def _enum(enum_cls: type[StrEnum], name: str) -> SAEnum:
    return SAEnum(enum_cls, name=name, values_callable=lambda e: [m.value for m in e])


class Candidate(TimestampMixin, Base):
    __tablename__ = "candidate"
    __table_args__ = (
        # Un candidato puede aplicar a varias vacantes; no dos veces a la misma.
        UniqueConstraint("vacancy_id", "email", name="uq_candidate_vacancy_email"),
        Index("ix_candidate_tenant_state", "tenant_id", "state"),
        Index("ix_candidate_tenant_vacancy", "tenant_id", "vacancy_id"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(ForeignKey("tenant.id", ondelete="RESTRICT"))
    vacancy_id: Mapped[UUID] = mapped_column(ForeignKey("vacancy.id", ondelete="RESTRICT"))

    full_name: Mapped[str] = mapped_column(Text)
    email: Mapped[str] = mapped_column(Text)
    phone: Mapped[str | None] = mapped_column(Text)
    whatsapp: Mapped[str | None] = mapped_column(Text)
    photo_url: Mapped[str | None] = mapped_column(Text)

    state: Mapped[CandidateState] = mapped_column(
        _enum(CandidateState, "candidate_state"),
        default=CandidateState.NEW,
        server_default="new",
    )
    state_updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    source: Mapped[RecruitmentSource] = mapped_column(
        _enum(RecruitmentSource, "recruitment_source"),
        default=RecruitmentSource.MANUAL,
        server_default="manual",
    )

    # Resultados de análisis IA (se llenan en la Fase 6).
    ai_summary: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    ai_match_score: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    ai_match_explanation: Mapped[str | None] = mapped_column(Text)


class CandidateStateHistory(Base):
    """Historial de transiciones, append-only: fuente de verdad para métricas
    de tiempo por etapa y auditoría del proceso."""

    __tablename__ = "candidate_state_history"

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(ForeignKey("tenant.id", ondelete="RESTRICT"))
    candidate_id: Mapped[UUID] = mapped_column(
        ForeignKey("candidate.id", ondelete="CASCADE"), index=True
    )
    from_state: Mapped[CandidateState | None] = mapped_column(
        _enum(CandidateState, "candidate_state")
    )
    to_state: Mapped[CandidateState] = mapped_column(_enum(CandidateState, "candidate_state"))
    changed_by: Mapped[UUID | None] = mapped_column(
        ForeignKey("app_user.id", ondelete="SET NULL")
    )
    trigger: Mapped[StateTrigger] = mapped_column(
        _enum(StateTrigger, "state_trigger"),
        default=StateTrigger.MANUAL,
        server_default="manual",
    )
    comment: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class CandidateNote(TimestampMixin, Base):
    """Comentarios internos del personal RH sobre un candidato."""

    __tablename__ = "candidate_note"

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(ForeignKey("tenant.id", ondelete="RESTRICT"))
    candidate_id: Mapped[UUID] = mapped_column(
        ForeignKey("candidate.id", ondelete="CASCADE"), index=True
    )
    author_id: Mapped[UUID] = mapped_column(ForeignKey("app_user.id", ondelete="RESTRICT"))
    body: Mapped[str] = mapped_column(Text)
