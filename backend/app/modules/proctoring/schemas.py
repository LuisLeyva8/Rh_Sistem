from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.modules.proctoring.models import (
    ProctoringEventType,
    ProctoringSessionStatus,
    ProctoringSeverity,
)


class SessionStartResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    status: ProctoringSessionStatus
    started_at: datetime


class ReportEventsRequest(BaseModel):
    """El candidato reporta tipos de evento; la severidad y la penalización
    las decide el backend."""

    events: list[ProctoringEventType] = Field(min_length=1, max_length=50)
    details: dict[str, Any] | None = None


class EventRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    event_type: ProctoringEventType
    severity: ProctoringSeverity
    occurred_at: datetime
    evidence_object_key: str | None
    details: dict[str, Any] | None


class SessionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    candidate_id: UUID
    exam_result_id: UUID
    status: ProctoringSessionStatus
    started_at: datetime
    ended_at: datetime | None
    integrity_score: Decimal | None


class SessionDetailRead(SessionRead):
    events: list[EventRead]
    # En vivo para sesiones activas; congelado para completadas.
    live_integrity_score: float


class EvidenceUrlRead(BaseModel):
    url: str
