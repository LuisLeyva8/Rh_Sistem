"""Catálogo tipado de bloques de workflow.

Cada tipo de bloque define:
- Un schema Pydantic para su `config` JSONB (extra prohibido: un typo en la
  config falla al guardar la plantilla, no en medio de un proceso).
- El estado del candidato que dispara al activarse y/o al completarse
  (trigger `workflow` en el historial). `None` = el bloque no mueve el embudo.
"""
from enum import StrEnum
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.modules.candidates.models import CandidateState
from app.modules.workflows.exceptions import InvalidBlockConfigError
from app.modules.workflows.models import BlockType


class MessageChannel(StrEnum):
    EMAIL = "email"
    WHATSAPP = "whatsapp"
    SMS = "sms"


class InterviewKind(StrEnum):
    HR = "hr"
    TECHNICAL = "technical"


class _BlockConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")


class CvReceptionConfig(_BlockConfig):
    require_cv: bool = True


class AiAnalysisConfig(_BlockConfig):
    # Umbral opcional de match; lo consumirá el análisis IA de la Fase 6.
    min_match_score: float | None = Field(default=None, ge=0, le=100)


class SendMessageConfig(_BlockConfig):
    channel: MessageChannel = MessageChannel.EMAIL
    template_code: str = Field(min_length=1, max_length=100)


class PsychometricTestConfig(_BlockConfig):
    # FK real a psychometric_test llega en la Fase 5.
    test_id: UUID | None = None
    passing_score: float | None = Field(default=None, ge=0, le=100)


class TechnicalExamConfig(_BlockConfig):
    question_count: int = Field(default=20, ge=5, le=50)
    passing_score: float | None = Field(default=None, ge=0, le=100)


class InterviewConfig(_BlockConfig):
    interview_type: InterviewKind = InterviewKind.HR
    duration_minutes: int = Field(default=60, ge=15, le=480)


class DocumentRequestConfig(_BlockConfig):
    documents: list[str] = Field(min_length=1)


class EvaluationCaptureConfig(_BlockConfig):
    form_name: str | None = None


class ReferenceCheckConfig(_BlockConfig):
    min_references: int = Field(default=1, ge=1, le=10)


class JobOfferConfig(_BlockConfig):
    expires_in_days: int = Field(default=7, ge=1, le=90)


class HiringConfig(_BlockConfig):
    pass


class RejectionConfig(_BlockConfig):
    notify_candidate: bool = True


CONFIG_SCHEMAS: dict[BlockType, type[_BlockConfig]] = {
    BlockType.CV_RECEPTION: CvReceptionConfig,
    BlockType.AI_ANALYSIS: AiAnalysisConfig,
    BlockType.SEND_MESSAGE: SendMessageConfig,
    BlockType.PSYCHOMETRIC_TEST: PsychometricTestConfig,
    BlockType.TECHNICAL_EXAM: TechnicalExamConfig,
    BlockType.INTERVIEW: InterviewConfig,
    BlockType.DOCUMENT_REQUEST: DocumentRequestConfig,
    BlockType.EVALUATION_CAPTURE: EvaluationCaptureConfig,
    BlockType.REFERENCE_CHECK: ReferenceCheckConfig,
    BlockType.JOB_OFFER: JobOfferConfig,
    BlockType.HIRING: HiringConfig,
    BlockType.REJECTION: RejectionConfig,
}


def validate_block_config(block_type: BlockType, config: dict[str, Any]) -> dict[str, Any]:
    """Valida la config contra el schema del tipo y la normaliza (aplica
    defaults). Lanza InvalidBlockConfigError con el detalle Pydantic."""
    schema = CONFIG_SCHEMAS[block_type]
    try:
        return schema.model_validate(config).model_dump(mode="json")
    except ValidationError as exc:
        raise InvalidBlockConfigError(block_type.value, exc.errors()) from exc


# Estado que dispara el bloque al ACTIVARSE (el candidato entra a la etapa).
_ON_ACTIVATE: dict[BlockType, CandidateState | None] = {
    BlockType.CV_RECEPTION: None,
    BlockType.AI_ANALYSIS: None,
    BlockType.SEND_MESSAGE: CandidateState.INVITED,
    BlockType.PSYCHOMETRIC_TEST: CandidateState.PSYCHOMETRIC_PENDING,
    BlockType.TECHNICAL_EXAM: CandidateState.TECHNICAL_EXAM,
    BlockType.INTERVIEW: CandidateState.HR_INTERVIEW,  # ajustado por config
    BlockType.DOCUMENT_REQUEST: None,
    BlockType.EVALUATION_CAPTURE: None,
    BlockType.REFERENCE_CHECK: None,
    BlockType.JOB_OFFER: CandidateState.JOB_OFFER,
    BlockType.HIRING: None,
    BlockType.REJECTION: None,
}

# Estado que dispara el bloque al COMPLETARSE (la etapa terminó).
_ON_COMPLETE: dict[BlockType, CandidateState | None] = {
    BlockType.CV_RECEPTION: None,
    BlockType.AI_ANALYSIS: None,
    BlockType.SEND_MESSAGE: None,
    BlockType.PSYCHOMETRIC_TEST: CandidateState.PSYCHOMETRIC_DONE,
    BlockType.TECHNICAL_EXAM: None,
    BlockType.INTERVIEW: None,
    BlockType.DOCUMENT_REQUEST: None,
    BlockType.EVALUATION_CAPTURE: None,
    BlockType.REFERENCE_CHECK: None,
    BlockType.JOB_OFFER: None,
    BlockType.HIRING: CandidateState.HIRED,
    BlockType.REJECTION: CandidateState.REJECTED,
}


def state_on_activate(block_type: BlockType, config: dict[str, Any]) -> CandidateState | None:
    if block_type is BlockType.INTERVIEW:
        if config.get("interview_type") == InterviewKind.TECHNICAL.value:
            return CandidateState.TECHNICAL_INTERVIEW
        return CandidateState.HR_INTERVIEW
    return _ON_ACTIVATE[block_type]


def state_on_complete(block_type: BlockType, config: dict[str, Any]) -> CandidateState | None:
    return _ON_COMPLETE[block_type]
