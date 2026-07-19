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
    VOICE_DETECTED = "voice_detected"
    CAMERA_LOST = "camera_lost"
    OTHER = "other"


class ProctoringSeverity(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class ProctoringVideoStatus(StrEnum):
    NOT_RECORDED = "not_recorded"
    RECORDING = "recording"
    CONSOLIDATING = "consolidating"
    READY = "ready"
    FAILED = "failed"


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
    # Exactamente uno de los dos (CHECK ck_proctoring_session_subject_xor):
    # examen técnico o prueba psicométrica.
    exam_result_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("exam_result.id", ondelete="CASCADE"), index=True
    )
    psychometric_result_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("psychometric_result.id", ondelete="CASCADE"), index=True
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
    video_status: Mapped[ProctoringVideoStatus] = mapped_column(
        _enum(ProctoringVideoStatus, "proctoring_video_status"),
        default=ProctoringVideoStatus.NOT_RECORDED,
        server_default="not_recorded",
    )
    # Lista de {"recording_id": str, "object_key": str} de videos consolidados.
    consolidated_video_keys: Mapped[list[dict[str, Any]] | None] = mapped_column(JSONB)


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


class ProctoringVideoSegment(Base):
    """Pedazo de video subido en vivo por el candidato (MediaRecorder con
    timeslice). Los segmentos de un mismo `recording_id`, concatenados en
    orden de `sequence_number`, reconstruyen un .webm válido — no requiere
    reencode. `recording_id` cambia si el candidato recarga la página
    (grabación nueva dentro de la misma sesión)."""

    __tablename__ = "proctoring_video_segment"

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(ForeignKey("tenant.id", ondelete="RESTRICT"))
    session_id: Mapped[UUID] = mapped_column(
        ForeignKey("proctoring_session.id", ondelete="CASCADE"), index=True
    )

    recording_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True))
    sequence_number: Mapped[int]
    object_key: Mapped[str] = mapped_column(Text)
    content_type: Mapped[str] = mapped_column(Text)
    size_bytes: Mapped[int]
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
