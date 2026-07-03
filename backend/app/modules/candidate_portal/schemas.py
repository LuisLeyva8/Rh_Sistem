from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.modules.candidate_portal.models import TokenPurpose
from app.modules.psychometrics.models import ResultStatus


class ExchangeRequest(BaseModel):
    token: str = Field(min_length=16, max_length=200)


class ExchangeResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    purpose: TokenPurpose
    candidate_name: str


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
