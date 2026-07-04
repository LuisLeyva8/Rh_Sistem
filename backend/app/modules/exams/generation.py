"""Generación de exámenes técnicos con Claude (corre en el worker arq).

Toma el examen en `generating`, arma el prompt con el contexto de la vacante
y persiste las preguntas validadas. Cualquier fallo (LLM caído, salida
inválida) deja el examen en `failed` con el detalle: RH puede crear otro.
"""
from __future__ import annotations

from uuid import UUID

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.ai.llm import LLMPort, LLMUnavailableError
from app.modules.ai.models import AiOperation, TenantUsageMetric
from app.modules.ai.prompts import EXAM_GENERATION_PROMPT, render_prompt
from app.modules.ai.repository import UsageMetricRepository
from app.modules.exams.exceptions import InvalidExamQuestionsError
from app.modules.exams.models import ExamStatus
from app.modules.exams.questions import EXAM_GENERATION_SCHEMA, validate_exam_questions
from app.modules.exams.repository import TechnicalExamRepository
from app.modules.vacancies.repository import VacancyRepository

logger = structlog.get_logger(__name__)

EXAM_GENERATION_SYSTEM = (
    "Eres un experto en evaluación técnica de candidatos. Diseñas exámenes "
    "rigurosos, calibrados al seniority y enfocados en las tecnologías de la "
    "vacante. Respondes solo con el JSON pedido."
)


async def run_exam_generation(
    session: AsyncSession, llm: LLMPort, *, tenant_id: UUID, exam_id: UUID
) -> bool:
    """Devuelve True si el examen quedó `ready`; False si no había nada que
    hacer o la generación falló (queda registrado en el examen)."""
    exams = TechnicalExamRepository(session)
    exam = await exams.get(tenant_id, exam_id)
    if exam is None:
        logger.warning("exam_generation_missing", exam_id=str(exam_id))
        return False
    if exam.status != ExamStatus.GENERATING:
        logger.info(
            "exam_generation_skipped_status", exam_id=str(exam_id), status=exam.status.value
        )
        return False
    vacancy = await VacancyRepository(session).get(tenant_id, exam.vacancy_id)
    if vacancy is None:
        exam.status = ExamStatus.FAILED
        exam.generation_error = "vacancy no longer exists"
        return False

    prompt = render_prompt(
        EXAM_GENERATION_PROMPT,
        title=vacancy.title,
        seniority=vacancy.seniority.value,
        description=vacancy.description,
        requirements=vacancy.requirements or "No especificados",
        technologies=", ".join(vacancy.technologies) or "No especificadas",
        question_count=str(exam.question_count),
    )
    try:
        result = await llm.generate_structured(
            system=EXAM_GENERATION_SYSTEM,
            user_text=prompt,
            schema=EXAM_GENERATION_SCHEMA,
        )
        questions = validate_exam_questions(result.data["questions"])
    except (LLMUnavailableError, InvalidExamQuestionsError) as exc:
        exam.status = ExamStatus.FAILED
        exam.generation_error = f"{exc.__class__.__name__}: {exc}"
        logger.warning(
            "exam_generation_failed", exam_id=str(exam_id), error=exc.__class__.__name__
        )
        return False

    exam.title = str(result.data["title"])[:200] or exam.title
    exam.description = str(result.data["description"]) or None
    exam.questions = questions
    exam.question_count = len(questions)
    exam.status = ExamStatus.READY
    exam.generation_model = result.model
    exam.generation_prompt_version = EXAM_GENERATION_PROMPT
    exam.generation_error = None

    usage = UsageMetricRepository(session)
    usage.add(
        TenantUsageMetric(
            tenant_id=tenant_id,
            operation=AiOperation.EXAM_GENERATION,
            model=result.model,
            prompt_version=EXAM_GENERATION_PROMPT,
            input_tokens=result.input_tokens,
            output_tokens=result.output_tokens,
            resource_id=exam_id,
        )
    )
    await usage.flush()
    logger.info(
        "exam_generation_completed", exam_id=str(exam_id), questions=len(questions)
    )
    return True
