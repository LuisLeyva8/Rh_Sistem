from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.modules.exams.models import ExamResultStatus, ExamSource, ExamStatus
from app.modules.exams.questions import ExamQuestion


class ExamCreate(BaseModel):
    question_count: int = Field(default=20, ge=5, le=50)
    time_limit_minutes: int | None = Field(default=None, ge=5, le=480)


class ManualExamCreate(BaseModel):
    """Usado tanto para crear como para editar (reemplazo completo) un
    examen manual — no hace falta un schema de update separado."""

    title: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=5000)
    time_limit_minutes: int | None = Field(default=None, ge=5, le=480)
    questions: list[ExamQuestion] = Field(min_length=1, max_length=50)


class ExamRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    vacancy_id: UUID
    title: str
    description: str | None
    question_count: int
    time_limit_minutes: int | None
    status: ExamStatus
    source: ExamSource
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
    """`questions_snapshot` y `answers` viajan aquí porque este endpoint
    solo lo consume RH/tenant_admin (nunca el candidato): permite reconstruir
    la revisión pregunta-por-pregunta sin un endpoint aparte."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    candidate_id: UUID
    exam_id: UUID | None
    exam_title: str
    status: ExamResultStatus
    questions_snapshot: list[dict[str, Any]]
    answers: dict[str, Any] | None
    score: Decimal | None
    grading_detail: list[dict[str, Any]] | None
    assigned_by: UUID | None
    submitted_at: datetime | None
    graded_at: datetime | None
    created_at: datetime


class PendingReviewResultRead(ExamResultRead):
    candidate_name: str


class ManualGradeItem(BaseModel):
    question_id: int = Field(ge=1)
    score: float = Field(ge=0)
    feedback: str | None = Field(default=None, max_length=4000)


class ManualGradeRequest(BaseModel):
    grades: list[ManualGradeItem] = Field(min_length=1, max_length=50)
