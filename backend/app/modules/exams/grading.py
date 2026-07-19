"""Calificación de exámenes técnicos.

Las preguntas de opción múltiple se califican determinista contra el
snapshot; las abiertas las califica Claude con crédito parcial (corre en el
worker arq). Al quedar `graded` se disparan los mismos efectos que el
psicométrico: avance del paso `technical_exam` del workflow (respetando
`passing_score`) y reglas `state_changed`. El candidato nunca ve su score.
"""
from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security.keycloak import Role
from app.modules.ai.llm import LLMPort, LLMUnavailableError
from app.modules.ai.models import AiOperation, TenantUsageMetric
from app.modules.ai.prompts import EXAM_GRADING_PROMPT, render_prompt
from app.modules.ai.queue import get_job_queue
from app.modules.ai.repository import UsageMetricRepository
from app.modules.candidates.models import Candidate
from app.modules.candidates.repository import CandidateRepository
from app.modules.exams.models import ExamResult, ExamResultStatus
from app.modules.exams.questions import (
    EXAM_GRADING_SCHEMA,
    ExamQuestion,
    ExamQuestionnaire,
    normalize_score,
    open_questions,
    score_multiple_choice,
)
from app.modules.exams.repository import ExamResultRepository
from app.modules.messaging.models import MessageTrigger
from app.modules.messaging.service import MessageService
from app.modules.rules.engine import RulesEngine
from app.modules.users.repository import UserRepository
from app.modules.workflows.engine import complete_matching_step
from app.modules.workflows.models import BlockType

logger = structlog.get_logger(__name__)

EXAM_GRADING_SYSTEM = (
    "Eres un evaluador técnico senior. Calificas respuestas abiertas contra "
    "la guía de respuesta esperada, con crédito parcial y criterio "
    "consistente. Respondes solo con el JSON pedido."
)


def finalize_graded_result(
    result: ExamResult,
    detail: list[dict[str, Any]],
    earned_points: float,
    max_points: float,
) -> None:
    result.grading_detail = sorted(detail, key=lambda d: int(d["question_id"]))
    result.score = normalize_score(earned_points, max_points)
    result.status = ExamResultStatus.GRADED
    result.graded_at = datetime.now(UTC)


async def apply_graded_effects(
    session: AsyncSession, candidate: Candidate, result: ExamResult
) -> None:
    """Efectos post-calificación: si el paso activo del workflow es el
    examen técnico se completa (con `passing_score` en la config y score
    menor queda activo — decide RH) y corren las reglas `state_changed`."""
    await complete_matching_step(
        session,
        result.tenant_id,
        result.candidate_id,
        block_type=BlockType.TECHNICAL_EXAM,
        score=float(result.score) if result.score is not None else None,
        comment=f"Examen técnico '{result.exam_title}' calificado",
    )
    await RulesEngine(session, queue=get_job_queue()).on_state_changed(candidate)

    staff = await UserRepository(session).list_by_roles(
        result.tenant_id, [Role.TENANT_ADMIN, Role.RH]
    )
    message_service = MessageService(session)
    for user in staff:
        try:
            await message_service.queue_system_notification(
                candidate,
                template_code="technical_exam_result_ready",
                default_name="Resultado de examen técnico listo",
                default_subject="Resultado de examen técnico disponible: $candidate_name",
                default_body=(
                    "El candidato $candidate_name completó el examen técnico "
                    "'$exam_title' en $vacancy_title con score $score.\n\n"
                    "Revisa el expediente para continuar el proceso."
                ),
                trigger=MessageTrigger.MANUAL,
                variables={
                    "exam_title": result.exam_title,
                    "score": str(result.score),
                },
                recipient_override=user.email,
            )
        except Exception:
            logger.warning(
                "result_ready_notification_failed",
                candidate_id=str(candidate.id),
                template_code="technical_exam_result_ready",
                recipient=user.email,
                exc_info=True,
            )


def _answers_block(opens: list[ExamQuestion], answers: dict[str, str]) -> str:
    entries = [
        {
            "question_id": question.id,
            "text": question.text,
            "expected_answer": question.expected_answer,
            "points": question.points,
            "candidate_answer": answers[str(question.id)],
        }
        for question in opens
    ]
    return json.dumps(entries, ensure_ascii=False, indent=2)


async def run_exam_grading(
    session: AsyncSession, llm: LLMPort, *, tenant_id: UUID, result_id: UUID
) -> bool:
    """Devuelve True si calificó. Un fallo del LLM propaga la excepción:
    arq reintenta el job y el resultado sigue en `submitted`."""
    results = ExamResultRepository(session)
    result = await results.get(tenant_id, result_id)
    if result is None:
        logger.warning("exam_grading_missing", result_id=str(result_id))
        return False
    if result.status != ExamResultStatus.SUBMITTED or result.answers is None:
        logger.info(
            "exam_grading_skipped_status",
            result_id=str(result_id),
            status=result.status.value,
        )
        return False
    candidate = await CandidateRepository(session).get(tenant_id, result.candidate_id)
    if candidate is None:
        logger.warning("exam_grading_candidate_missing", result_id=str(result_id))
        return False

    questionnaire = ExamQuestionnaire.model_validate(
        {"questions": result.questions_snapshot}
    )
    answers: dict[str, str] = dict(result.answers)
    detail, earned = score_multiple_choice(questionnaire, answers)
    opens = open_questions(questionnaire)
    ai_opens = [q for q in opens if q.grading_mode == "ai"]
    human_opens = [q for q in opens if q.grading_mode == "human"]

    if ai_opens:
        llm_result = await llm.generate_structured(
            system=EXAM_GRADING_SYSTEM,
            user_text=render_prompt(
                EXAM_GRADING_PROMPT, answers_block=_answers_block(ai_opens, answers)
            ),
            schema=EXAM_GRADING_SCHEMA,
        )
        grades = {int(g["question_id"]): g for g in llm_result.data["grades"]}
        for question in ai_opens:
            grade = grades.get(question.id)
            if grade is None:
                raise LLMUnavailableError(f"grading missing question {question.id}")
            # Clamp defensivo: el schema no impone rangos numéricos.
            points = min(max(float(grade["score"]), 0.0), question.points)
            earned += points
            detail.append(
                {
                    "question_id": question.id,
                    "kind": "open",
                    "earned_points": points,
                    "max_points": question.points,
                    "feedback": str(grade["feedback"]),
                }
            )
        usage = UsageMetricRepository(session)
        usage.add(
            TenantUsageMetric(
                tenant_id=tenant_id,
                operation=AiOperation.EXAM_GRADING,
                model=llm_result.model,
                prompt_version=EXAM_GRADING_PROMPT,
                input_tokens=llm_result.input_tokens,
                output_tokens=llm_result.output_tokens,
                resource_id=result_id,
            )
        )
        await usage.flush()

    if human_opens:
        # MC + abiertas IA ya calificadas; el resto lo cierra RH manualmente.
        result.grading_detail = sorted(detail, key=lambda d: int(d["question_id"]))
        result.status = ExamResultStatus.PENDING_REVIEW
        await results.flush()
        logger.info(
            "exam_grading_pending_review",
            result_id=str(result_id),
            pending_question_ids=[q.id for q in human_opens],
        )
        return False

    finalize_graded_result(result, detail, earned, questionnaire.max_points())
    await apply_graded_effects(session, candidate, result)
    logger.info(
        "exam_grading_completed", result_id=str(result_id), score=str(result.score)
    )
    return True
