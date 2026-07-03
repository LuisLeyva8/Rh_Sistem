from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.modules.ai.models import AiOperation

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
    },
    "required": ["summary", "match_score", "match_explanation"],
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


class CvAnalysis(BaseModel):
    """Validación estricta de la salida del modelo."""

    model_config = ConfigDict(extra="forbid")

    summary: CvSummary
    match_score: float = Field(ge=0, le=100)
    match_explanation: str = Field(min_length=1)


class AnalysisQueuedResponse(BaseModel):
    queued: bool = True
    detail: str


class UsageSummaryRead(BaseModel):
    operation: AiOperation
    calls: int
    input_tokens: int
    output_tokens: int
