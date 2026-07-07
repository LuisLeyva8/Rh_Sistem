from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.modules.ai.models import AiOperation

MatchLevel = Literal["cumple", "parcial", "no_cumple"]

# JSON Schema para structured outputs de la API (sin constraints numéricos:
# no los soporta; la validación fina la hace CvAnalysis abajo).
CV_ANALYSIS_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "summary": {
            "type": "object",
            "properties": {
                "profile_summary": {"type": "string"},
                "experience_years": {"type": ["number", "null"]},
                "roles": {"type": "array", "items": {"type": "string"}},
                "education": {"type": "array", "items": {"type": "string"}},
                "technologies": {"type": "array", "items": {"type": "string"}},
                "achievements": {"type": "array", "items": {"type": "string"}},
            },
            "required": [
                "profile_summary",
                "experience_years",
                "roles",
                "education",
                "technologies",
                "achievements",
            ],
            "additionalProperties": False,
        },
        "match_score": {"type": "number"},
        "match_explanation": {"type": "string"},
        "criteria_breakdown": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "criterion": {"type": "string"},
                    "match_level": {"type": "string", "enum": ["cumple", "parcial", "no_cumple"]},
                    "detail": {"type": "string"},
                },
                "required": ["criterion", "match_level", "detail"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["summary", "match_score", "match_explanation", "criteria_breakdown"],
    "additionalProperties": False,
}


class CvSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    profile_summary: str
    experience_years: float | None
    roles: list[str]
    education: list[str]
    technologies: list[str]
    achievements: list[str]


class CriterionAssessment(BaseModel):
    """Comparación puntual de un criterio del CV contra el requisito de la vacante."""

    model_config = ConfigDict(extra="forbid")

    criterion: str
    match_level: MatchLevel
    detail: str


class CvAnalysis(BaseModel):
    """Validación estricta de la salida del modelo."""

    model_config = ConfigDict(extra="forbid")

    summary: CvSummary
    match_score: float = Field(ge=0, le=100)
    match_explanation: str = Field(min_length=1)
    criteria_breakdown: list[CriterionAssessment]


class AnalysisQueuedResponse(BaseModel):
    queued: bool = True
    detail: str


class UsageSummaryRead(BaseModel):
    operation: AiOperation
    calls: int
    input_tokens: int
    output_tokens: int
