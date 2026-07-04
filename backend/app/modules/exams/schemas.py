from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.modules.exams.models import ExamResultStatus, ExamStatus


class ExamCreate(BaseModel):
    question_count: int = Field(default=20, ge=5, le=50)
    time_limit_minutes: int | None = Field(default=None, ge=5, le=480)


class ExamRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    vacancy_id: UUID
    title: str
    description: str | None
    question_count: int
    time_limit_minutes: int | None
    status: ExamStatus
    generation_model: str | None
    generation_error: str | None
    created_by: UUID | None
    created_at: datetime


class ExamDetailRead(ExamRead):
    """Incluye las preguntas COMPLETAS (respuestas correctas y guías de
    calificación): solo la ve el personal del tenant, nunca el candidato."""

    questions: list[dict[str, Any]] | None


class ExamQueuedResponse(BaseModel):
    queued: bool = True
    detail: str


class AssignExamRequest(BaseModel):
    exam_id: UUID
    expires_in_days: int = Field(default=7, ge=1, le=30)


class ExamAssignmentRead(BaseModel):
    """Respuesta de la asignación. `magic_link` incluye el token en claro:
    solo se muestra aquí; en BD queda únicamente el hash."""

    result_id: UUID
    exam_id: UUID
    exam_title: str
    magic_link: str
    token_expires_at: datetime


class ExamResultRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    candidate_id: UUID
    exam_id: UUID | None
    exam_title: str
    status: ExamResultStatus
    score: Decimal | None
    grading_detail: list[dict[str, Any]] | None
    assigned_by: UUID | None
    submitted_at: datetime | None
    graded_at: datetime | None
    created_at: datetime
