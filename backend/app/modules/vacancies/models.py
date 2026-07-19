from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    text,
)
from sqlalchemy import Enum as SAEnum
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin


class ContractType(StrEnum):
    PERMANENT = "permanent"
    TEMPORARY = "temporary"
    PROJECT = "project"
    INTERNSHIP = "internship"


class WorkMode(StrEnum):
    ONSITE = "onsite"
    REMOTE = "remote"
    HYBRID = "hybrid"


class Seniority(StrEnum):
    JUNIOR = "junior"
    MID = "mid"
    SENIOR = "senior"
    LEAD = "lead"


class RecruitmentSource(StrEnum):
    """Origen de la vacante o del candidato. Compartido con candidates."""

    INDEED = "indeed"
    OCC = "occ"
    COMPUTRABAJO = "computrabajo"
    LINKEDIN = "linkedin"
    INTERNAL = "internal"
    FACEBOOK = "facebook"
    MANUAL = "manual"
    # Postulación propia desde la bolsa de trabajo pública (sin cuenta).
    PUBLIC_BOARD = "public_board"


class VacancyStatus(StrEnum):
    DRAFT = "draft"
    OPEN = "open"
    PAUSED = "paused"
    CLOSED = "closed"
    CANCELLED = "cancelled"


def _enum(enum_cls: type[StrEnum], name: str) -> SAEnum:
    return SAEnum(enum_cls, name=name, values_callable=lambda e: [m.value for m in e])


class Vacancy(TimestampMixin, Base):
    __tablename__ = "vacancy"
    __table_args__ = (
        CheckConstraint(
            "salary_max IS NULL OR salary_min IS NULL OR salary_max >= salary_min",
            name="ck_vacancy_salary_range",
        ),
        CheckConstraint("positions_count > 0", name="ck_vacancy_positions_positive"),
        Index("ix_vacancy_tenant_status", "tenant_id", "status"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(
        ForeignKey("tenant.id", ondelete="RESTRICT"), index=True
    )
    created_by: Mapped[UUID] = mapped_column(ForeignKey("app_user.id", ondelete="RESTRICT"))
    assigned_recruiter_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("app_user.id", ondelete="RESTRICT")
    )

    title: Mapped[str] = mapped_column(Text)
    area: Mapped[str | None] = mapped_column(Text)
    department: Mapped[str | None] = mapped_column(Text)
    # Ciudad/región mostrada en la bolsa de trabajo pública (distinta de
    # `area`/`department`, que son unidades organizacionales internas).
    location: Mapped[str | None] = mapped_column(Text)
    description: Mapped[str] = mapped_column(Text)
    requirements: Mapped[str | None] = mapped_column(Text)

    salary_min: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    salary_max: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    currency: Mapped[str] = mapped_column(String(3), default="MXN", server_default="MXN")

    contract_type: Mapped[ContractType] = mapped_column(_enum(ContractType, "contract_type"))
    work_mode: Mapped[WorkMode] = mapped_column(_enum(WorkMode, "work_mode"))
    seniority: Mapped[Seniority] = mapped_column(_enum(Seniority, "seniority"))

    competencies: Mapped[list[str]] = mapped_column(
        JSONB, default=list, server_default=text("'[]'::jsonb")
    )
    technologies: Mapped[list[str]] = mapped_column(
        JSONB, default=list, server_default=text("'[]'::jsonb")
    )
    positions_count: Mapped[int] = mapped_column(Integer, default=1, server_default="1")

    source: Mapped[RecruitmentSource] = mapped_column(
        _enum(RecruitmentSource, "recruitment_source"),
        default=RecruitmentSource.MANUAL,
        server_default="manual",
    )
    status: Mapped[VacancyStatus] = mapped_column(
        _enum(VacancyStatus, "vacancy_status"),
        default=VacancyStatus.DRAFT,
        server_default="draft",
    )
    opens_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    closes_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # Publicación en la bolsa de trabajo pública: opt-in explícito, separado
    # de `status == open` (una vacante puede estar abierta internamente sin
    # exponerse al público, ej. reclutamiento confidencial).
    is_public: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))

    # Plantilla de workflow aplicada a los candidatos que se registren en
    # esta vacante (Fase 4). Debe estar publicada al asignarla.
    workflow_template_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("workflow_template.id", ondelete="SET NULL")
    )
