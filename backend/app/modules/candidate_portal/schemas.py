from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.modules.candidate_portal.models import TokenPurpose
from app.modules.exams.models import ExamResultStatus
from app.modules.psychometrics.models import ResultStatus
from app.modules.tenants.models import TenantTextSize, TenantThemeStyle


class ExchangeRequest(BaseModel):
    token: str = Field(min_length=16, max_length=200)


class ExchangeResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    purpose: TokenPurpose
    candidate_name: str
    theme_style: TenantThemeStyle
    text_size: TenantTextSize
    primary_color: str | None
    secondary_color: str | None
    title_color: str | None
    subtitle_color: str | None
    button_text_color: str | None
    input_text_color: str | None


class PsychometricView(BaseModel):
    """Lo que ve el candidato: preguntas sin puntajes, nunca el score."""

    test_name: str
    instructions: str | None
    time_limit_minutes: int | None
    status: ResultStatus
    questions: list[dict[str, Any]] | None
    completed_at: datetime | None


class SubmitAnswersRequest(BaseModel):
    # id de pregunta (string, viene de JSON) → value de la opción elegida.
    answers: dict[str, str] = Field(min_length=1)


class SubmitAnswersResponse(BaseModel):
    status: ResultStatus
    completed_at: datetime


class TechnicalExamView(BaseModel):
    """Lo que ve el candidato: preguntas sin respuestas correctas ni guías
    de calificación, nunca el score."""

    exam_title: str
    time_limit_minutes: int | None
    status: ExamResultStatus
    questions: list[dict[str, Any]] | None
    submitted_at: datetime | None


class SubmitExamAnswersRequest(BaseModel):
    # id de pregunta (string, viene de JSON) → opción elegida o texto libre.
    answers: dict[str, str] = Field(min_length=1)


class SubmitExamAnswersResponse(BaseModel):
    """`graded` si el examen era solo opción múltiple; `submitted` si hay
    abiertas esperando calificación IA. Sin score: el candidato no lo ve."""

    status: ExamResultStatus
    submitted_at: datetime
