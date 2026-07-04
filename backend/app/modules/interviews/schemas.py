from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.modules.interviews.models import (
    InterviewKind,
    InterviewStatus,
    MeetingProvider,
    Recommendation,
)

_Criterion = Annotated[str, StringConstraints(min_length=1, max_length=100)]
_Score = Annotated[int, Field(ge=1, le=5)]


def compute_overall_score(scores: dict[str, int]) -> Decimal:
    """Promedio de criterios 1-5 normalizado a 0-100."""
    average = Decimal(sum(scores.values())) / Decimal(len(scores))
    return (average / Decimal(5) * Decimal(100)).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )


class InterviewCreate(BaseModel):
    interviewer_id: UUID
    kind: InterviewKind
    scheduled_at: datetime
    duration_minutes: int = Field(default=60, ge=15, le=480)
    meeting_provider: MeetingProvider | None = None
    meeting_url: str | None = Field(default=None, max_length=2000)
    location: str | None = Field(default=None, max_length=500)
    notes: str | None = Field(default=None, max_length=5000)


class InterviewUpdate(BaseModel):
    """Reagendar/ajustar una entrevista aún `scheduled`."""

    scheduled_at: datetime | None = None
    duration_minutes: int | None = Field(default=None, ge=15, le=480)
    meeting_provider: MeetingProvider | None = None
    meeting_url: str | None = Field(default=None, max_length=2000)
    location: str | None = Field(default=None, max_length=500)
    notes: str | None = Field(default=None, max_length=5000)


class InterviewRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    candidate_id: UUID
    vacancy_id: UUID
    interviewer_id: UUID
    scheduled_by: UUID | None
    kind: InterviewKind
    status: InterviewStatus
    scheduled_at: datetime
    duration_minutes: int
    meeting_provider: MeetingProvider | None
    meeting_url: str | None
    location: str | None
    notes: str | None
    created_at: datetime


class EvaluationCreate(BaseModel):
    # {criterio: 1-5}; los criterios los define el evaluador (ej.
    # comunicación, técnica, cultura).
    scores: dict[_Criterion, _Score] = Field(min_length=1, max_length=20)
    recommendation: Recommendation
    strengths: str | None = Field(default=None, max_length=5000)
    weaknesses: str | None = Field(default=None, max_length=5000)
    comments: str | None = Field(default=None, max_length=5000)


class EvaluationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    interview_id: UUID
    evaluator_id: UUID
    scores: dict[str, int]
    overall_score: Decimal
    recommendation: Recommendation
    strengths: str | None
    weaknesses: str | None
    comments: str | None
    created_at: datetime
