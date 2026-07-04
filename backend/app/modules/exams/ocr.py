"""OCR de exámenes aplicados en papel (corre en el worker arq).

El RH sube el escaneo (PDF o imagen) de un `exam_result` pendiente; Claude
extrae las respuestas contra el snapshot de preguntas y, si están completas,
el resultado pasa a `submitted` y se califica con la misma ruta que el
portal (MC determinista + abiertas con IA, workflow y reglas incluidos).
Respuestas ilegibles/incompletas dejan el resultado `pending` con el detalle
en el log: el RH puede volver a subir un escaneo mejor.
"""
from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.storage import StoragePort
from app.modules.ai.llm import LLMPort, LLMUnavailableError
from app.modules.ai.models import AiOperation, TenantUsageMetric
from app.modules.ai.prompts import EXAM_OCR_PROMPT, render_prompt
from app.modules.ai.repository import UsageMetricRepository
from app.modules.exams.exceptions import InvalidExamAnswersError
from app.modules.exams.grading import run_exam_grading
from app.modules.exams.models import ExamResultStatus
from app.modules.exams.questions import sanitize_exam_questions, validate_answers
from app.modules.exams.repository import ExamResultRepository

logger = structlog.get_logger(__name__)

EXAM_OCR_SYSTEM = (
    "Eres un transcriptor meticuloso de exámenes en papel. Extraes las "
    "respuestas del candidato tal como aparecen, sin corregirlas ni "
    "completarlas. Respondes solo con el JSON pedido."
)

EXAM_OCR_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "answers": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "question_id": {"type": "integer"},
                    "answer": {"type": "string"},
                },
                "required": ["question_id", "answer"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["answers"],
    "additionalProperties": False,
}

SCAN_CONTENT_TYPES = ("application/pdf", "image/png", "image/jpeg")
MAX_SCAN_BYTES = 10 * 1024 * 1024  # 10 MB


async def run_exam_ocr(
    session: AsyncSession,
    storage: StoragePort,
    llm: LLMPort,
    *,
    tenant_id: UUID,
    result_id: UUID,
) -> bool:
    """Devuelve True si extrajo respuestas válidas y disparó la calificación."""
    results = ExamResultRepository(session)
    result = await results.get(tenant_id, result_id)
    if result is None or result.scan_object_key is None:
        logger.warning("exam_ocr_missing", result_id=str(result_id))
        return False
    if result.status != ExamResultStatus.PENDING:
        logger.info(
            "exam_ocr_skipped_status", result_id=str(result_id), status=result.status.value
        )
        return False

    scan_bytes = await storage.get_object(result.scan_object_key)
    is_pdf = result.scan_object_key.endswith(".pdf")
    questions_block = json.dumps(
        sanitize_exam_questions(result.questions_snapshot), ensure_ascii=False, indent=2
    )
    llm_result = await llm.generate_structured(
        system=EXAM_OCR_SYSTEM,
        user_text=render_prompt(EXAM_OCR_PROMPT, questions_block=questions_block),
        schema=EXAM_OCR_SCHEMA,
        document_pdf=scan_bytes if is_pdf else None,
        image=None if is_pdf else scan_bytes,
        image_media_type=(
            "image/png" if result.scan_object_key.endswith(".png") else "image/jpeg"
        ),
    )
    answers = {str(a["question_id"]): str(a["answer"]) for a in llm_result.data["answers"]}

    usage = UsageMetricRepository(session)
    usage.add(
        TenantUsageMetric(
            tenant_id=tenant_id,
            operation=AiOperation.EXAM_OCR,
            model=llm_result.model,
            prompt_version=EXAM_OCR_PROMPT,
            input_tokens=llm_result.input_tokens,
            output_tokens=llm_result.output_tokens,
            resource_id=result_id,
        )
    )
    await usage.flush()

    try:
        validate_answers(result.questions_snapshot, answers)
    except InvalidExamAnswersError as exc:
        # OCR incompleto/ilegible: el resultado sigue pendiente; RH puede
        # subir un escaneo mejor.
        logger.warning(
            "exam_ocr_invalid_answers", result_id=str(result_id), reason=str(exc.details)
        )
        return False

    result.answers = answers
    result.submitted_at = datetime.now(UTC)
    result.status = ExamResultStatus.SUBMITTED
    await results.flush()
    logger.info("exam_ocr_extracted", result_id=str(result_id), answers=len(answers))

    try:
        return await run_exam_grading(session, llm, tenant_id=tenant_id, result_id=result_id)
    except LLMUnavailableError:
        # Las respuestas ya quedaron `submitted`; el RH puede reintentar la
        # calificación (o el cron/reintento del job la retoma).
        logger.warning("exam_ocr_grading_deferred", result_id=str(result_id))
        return False
