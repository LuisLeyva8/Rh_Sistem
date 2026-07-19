"""Análisis de CV con Claude (corre en el worker arq, nunca en el request).

Toma el CV más reciente del candidato (PDF en MinIO), lo manda como documento
nativo junto con el contexto de la vacante y llena `ai_summary`,
`ai_match_score` y `ai_match_explanation`. La IA recomienda; la decisión
siempre es del equipo de RH.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any
from uuid import UUID

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.storage import StoragePort
from app.modules.ai.llm import LLMPort
from app.modules.ai.models import AiOperation, TenantUsageMetric
from app.modules.ai.prompts import CV_ANALYSIS_PROMPT, render_prompt
from app.modules.ai.queue import get_job_queue
from app.modules.ai.repository import UsageMetricRepository
from app.modules.ai.schemas import CV_ANALYSIS_SCHEMA, CvAnalysis
from app.modules.candidates.models import CandidateNote
from app.modules.candidates.repository import CandidateRepository
from app.modules.documents.models import DocumentType
from app.modules.documents.repository import DocumentRepository
from app.modules.interviews.models import Interview, InterviewEvaluation, InterviewKind
from app.modules.interviews.repository import EvaluationRepository, InterviewRepository
from app.modules.rules.engine import RulesEngine
from app.modules.vacancies.repository import VacancyRepository
from app.modules.workflows.engine import complete_matching_step
from app.modules.workflows.models import BlockType

logger = structlog.get_logger(__name__)

CV_ANALYSIS_SYSTEM = (
    "Eres un analista senior de reclutamiento técnico. Evalúas CVs contra "
    "vacantes con criterio estricto y justificas cada conclusión. Respondes "
    "solo con el JSON pedido."
)


async def find_latest_cv_key(
    session: AsyncSession, tenant_id: UUID, candidate_id: UUID
) -> str | None:
    documents = await DocumentRepository(session).list_by_candidate(tenant_id, candidate_id)
    for document in documents:  # ya viene ordenado por created_at desc
        if document.doc_type == DocumentType.CV and document.content_type == "application/pdf":
            return document.object_key
    return None


def _render_notes(notes: list[CandidateNote]) -> str:
    if not notes:
        return "Sin notas internas registradas."
    # Más recientes primero, tal como las devuelve el repositorio.
    return "\n".join(f"- ({note.created_at:%Y-%m-%d}): {note.body}" for note in notes)


_INTERVIEW_KIND_LABELS = {InterviewKind.HR: "RH", InterviewKind.TECHNICAL: "Técnica"}
_RECOMMENDATION_LABELS = {
    "strong_yes": "Fuertemente a favor",
    "yes": "A favor",
    "neutral": "Neutral",
    "no": "En contra",
    "strong_no": "Fuertemente en contra",
}


def _render_evaluations(
    interviews: list[Interview], evaluations_by_interview: dict[UUID, list[InterviewEvaluation]]
) -> str:
    lines: list[str] = []
    for interview in interviews:
        for evaluation in evaluations_by_interview.get(interview.id, []):
            kind_label = _INTERVIEW_KIND_LABELS.get(interview.kind, interview.kind.value)
            recommendation_label = _RECOMMENDATION_LABELS.get(
                evaluation.recommendation.value, evaluation.recommendation.value
            )
            scores = ", ".join(f"{k}: {v}/5" for k, v in evaluation.scores.items())
            parts = [
                f"- Entrevista {kind_label} ({interview.scheduled_at:%Y-%m-%d}):"
                f" puntaje general {evaluation.overall_score}/100,"
                f" recomendación: {recommendation_label}."
            ]
            if scores:
                parts.append(f"  Criterios: {scores}.")
            if evaluation.strengths:
                parts.append(f"  Fortalezas: {evaluation.strengths}")
            if evaluation.weaknesses:
                parts.append(f"  Áreas de oportunidad: {evaluation.weaknesses}")
            if evaluation.comments:
                parts.append(f"  Comentarios: {evaluation.comments}")
            lines.append(" ".join(parts))
    if not lines:
        return "Sin evaluaciones de entrevista registradas."
    return "\n".join(lines)


def _technologies_comparison(
    candidate_technologies: list[str], vacancy_technologies: list[str]
) -> dict[str, list[str]]:
    """Compara tecnologías del CV (extraídas por la IA) contra las de la
    vacante, sin distinguir mayúsculas/acentos exactos de más."""
    candidate_by_key = {tech.strip().lower(): tech for tech in candidate_technologies}
    vacancy_by_key = {tech.strip().lower(): tech for tech in vacancy_technologies}
    matched = [vacancy_by_key[key] for key in vacancy_by_key if key in candidate_by_key]
    missing = [vacancy_by_key[key] for key in vacancy_by_key if key not in candidate_by_key]
    extra = [candidate_by_key[key] for key in candidate_by_key if key not in vacancy_by_key]
    return {
        "matched_technologies": matched,
        "missing_technologies": missing,
        "extra_technologies": extra,
    }


async def run_cv_analysis(
    session: AsyncSession,
    storage: StoragePort,
    llm: LLMPort,
    *,
    tenant_id: UUID,
    candidate_id: UUID,
) -> bool:
    """Devuelve True si analizó; False si faltan insumos (sin CV, candidato
    inexistente) — eso no es un error del job."""
    candidates = CandidateRepository(session)
    candidate = await candidates.get(tenant_id, candidate_id)
    if candidate is None:
        logger.warning("cv_analysis_candidate_missing", candidate_id=str(candidate_id))
        return False
    vacancy = await VacancyRepository(session).get(tenant_id, candidate.vacancy_id)
    if vacancy is None:
        logger.warning("cv_analysis_vacancy_missing", candidate_id=str(candidate_id))
        return False
    cv_key = await find_latest_cv_key(session, tenant_id, candidate_id)
    if cv_key is None:
        logger.info("cv_analysis_skipped_no_cv", candidate_id=str(candidate_id))
        return False

    notes = await candidates.list_notes(tenant_id, candidate_id)

    interviews = await InterviewRepository(session).list_by_candidate(tenant_id, candidate_id)
    evaluation_repo = EvaluationRepository(session)
    evaluations_by_interview = {
        interview.id: await evaluation_repo.list_by_interview(tenant_id, interview.id)
        for interview in interviews
    }
    evaluation_count = sum(len(evals) for evals in evaluations_by_interview.values())

    pdf_bytes = await storage.get_object(cv_key)
    prompt = render_prompt(
        CV_ANALYSIS_PROMPT,
        today=date.today().isoformat(),
        title=vacancy.title,
        seniority=vacancy.seniority.value,
        description=vacancy.description,
        requirements=vacancy.requirements or "No especificados",
        technologies=", ".join(vacancy.technologies) or "No especificadas",
        competencies=", ".join(vacancy.competencies) or "No especificadas",
        notes=_render_notes(notes),
        interview_evaluations=_render_evaluations(interviews, evaluations_by_interview),
    )
    result = await llm.generate_structured(
        system=CV_ANALYSIS_SYSTEM,
        user_text=prompt,
        schema=CV_ANALYSIS_SCHEMA,
        document_pdf=pdf_bytes,
    )
    analysis = CvAnalysis.model_validate(result.data)

    ai_summary: dict[str, Any] = {
        "profile": analysis.summary.model_dump(),
        "criteria_breakdown": [item.model_dump() for item in analysis.criteria_breakdown],
        "comparison": _technologies_comparison(analysis.summary.technologies, vacancy.technologies),
        "notes_considered": len(notes),
        "evaluations_considered": evaluation_count,
    }

    candidate.ai_summary = ai_summary
    candidate.ai_match_score = Decimal(str(round(analysis.match_score, 2)))
    candidate.ai_match_explanation = analysis.match_explanation

    usage = UsageMetricRepository(session)
    usage.add(
        TenantUsageMetric(
            tenant_id=tenant_id,
            operation=AiOperation.CV_ANALYSIS,
            model=result.model,
            prompt_version=CV_ANALYSIS_PROMPT,
            input_tokens=result.input_tokens,
            output_tokens=result.output_tokens,
            resource_id=candidate_id,
        )
    )
    await usage.flush()

    # Ejecutor real del bloque `ai_analysis`: si es el paso activo del
    # workflow se completa (con `min_match_score` en la config y score
    # menor queda activo — decide RH) y corren las reglas `state_changed`
    # (ej. "ai_match_score > 70 → invitar").
    await complete_matching_step(
        session,
        tenant_id,
        candidate_id,
        block_type=BlockType.AI_ANALYSIS,
        score=analysis.match_score,
        comment="Análisis IA del CV completado",
        passing_key="min_match_score",
    )
    await RulesEngine(session, queue=get_job_queue()).on_state_changed(candidate)

    logger.info(
        "cv_analysis_completed",
        candidate_id=str(candidate_id),
        match_score=str(candidate.ai_match_score),
    )
    return True
