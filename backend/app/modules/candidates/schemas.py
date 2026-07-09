from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.core.pagination import PageParams
from app.modules.candidates.models import CandidateState, StateTrigger
from app.modules.interviews.models import InterviewKind, Recommendation
from app.modules.vacancies.models import RecruitmentSource


class CandidateFilterParams(PageParams):
    vacancy_id: UUID | None = None
    state: CandidateState | None = None


class CandidateCreate(BaseModel):
    vacancy_id: UUID
    full_name: str = Field(min_length=1, max_length=200)
    email: EmailStr
    phone: str | None = None
    whatsapp: str | None = None
    photo_url: str | None = None
    source: RecruitmentSource = RecruitmentSource.MANUAL
    notify_candidate: bool = False


class CandidateUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=200)
    email: EmailStr | None = None
    phone: str | None = None
    whatsapp: str | None = None
    photo_url: str | None = None


class CandidateRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    tenant_id: UUID
    vacancy_id: UUID
    full_name: str
    email: str
    phone: str | None
    whatsapp: str | None
    photo_url: str | None
    state: CandidateState
    state_updated_at: datetime
    source: RecruitmentSource
    ai_match_score: Decimal | None
    ai_match_explanation: str | None
    ai_summary: dict[str, Any] | None
    created_at: datetime


class TransitionRequest(BaseModel):
    to_state: CandidateState
    comment: str | None = Field(default=None, max_length=2000)


class StateHistoryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    from_state: CandidateState | None
    to_state: CandidateState
    changed_by: UUID | None
    trigger: StateTrigger
    comment: str | None
    created_at: datetime


class NoteCreate(BaseModel):
    body: str = Field(min_length=1, max_length=5000)


class NoteRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    author_id: UUID
    body: str
    created_at: datetime


class CandidateInterviewEvaluationRead(BaseModel):
    """Evaluación de una entrevista del candidato, con el contexto de la
    entrevista para mostrarla sin tener que cruzarla a mano con `/interviews`."""

    id: UUID
    interview_id: UUID
    interview_kind: InterviewKind
    interview_scheduled_at: datetime
    evaluator_id: UUID
    scores: dict[str, int]
    overall_score: Decimal
    recommendation: Recommendation
    strengths: str | None
    weaknesses: str | None
    comments: str | None
    created_at: datetime
