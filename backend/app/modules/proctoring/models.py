from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, Index, Numeric, Text, func
from sqlalchemy import Enum as SAEnum
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class ProctoringSessionStatus(StrEnum):
    ACTIVE = "active"
    COMPLETED = "completed"


class ProctoringEventType(StrEnum):
    TAB_SWITCH = "tab_switch"
    WINDOW_BLUR = "window_blur"
    FULLSCREEN_EXIT = "fullscreen_exit"
    FACE_MISSING = "face_missing"
    MULTIPLE_FACES = "multiple_faces"
    FORBIDDEN_DEVICE = "forbidden_device"
    PASTE = "paste"
    OTHER = "other"


class ProctoringSeverity(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


def _enum(enum_cls: type[StrEnum], name: str) -> SAEnum:
    return SAEnum(enum_cls, name=name, values_callable=lambda e: [m.value for m in e])


class ProctoringSession(Base):
    """Supervisión de la aplicación de un examen técnico en el portal. El
    frontend del candidato reporta eventos; la severidad la fija el backend
    (el cliente no es confiable). Al terminar se congela el índice de
    integridad (100 - penalizaciones, piso 0)."""

    __tablename__ = "proctoring_session"
    __table_args__ = (
        Index("ix_proctoring_session_tenant_candidate", "tenant_id", "candidate_id"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(ForeignKey("tenant.id", ondelete="RESTRICT"))
    candidate_id: Mapped[UUID] = mapped_column(
        ForeignKey("candidate.id", ondelete="CASCADE"), index=True
    )
    exam_result_id: Mapped[UUID] = mapped_column(
        ForeignKey("exam_result.id", ondelete="CASCADE"), index=True
    )

    status: Mapped[ProctoringSessionStatus] = mapped_column(
        _enum(ProctoringSessionStatus, "proctoring_session_status"),
        default=ProctoringSessionStatus.ACTIVE,
        server_default="active",
    )
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # 0-100, congelado al completar la sesión.
    integrity_score: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))


class ProctoringEvent(Base):
    """Evento reportado durante la sesión (append-only). `evidence_object_key`
    apunta al bucket `proctoring-evidence` de MinIO."""

    __tablename__ = "proctoring_event"

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(ForeignKey("tenant.id", ondelete="RESTRICT"))
    session_id: Mapped[UUID] = mapped_column(
        ForeignKey("proctoring_session.id", ondelete="CASCADE"), index=True
    )

    event_type: Mapped[ProctoringEventType] = mapped_column(
        _enum(ProctoringEventType, "proctoring_event_type")
    )
    severity: Mapped[ProctoringSeverity] = mapped_column(
        _enum(ProctoringSeverity, "proctoring_severity")
    )
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    evidence_object_key: Mapped[str | None] = mapped_column(Text)
    details: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
