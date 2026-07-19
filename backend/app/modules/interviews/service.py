"""Entrevistas: agenda, ciclo de vida y evaluación estructurada.

Aquí se activa el rol `interviewer`: ve solo sus entrevistas y captura su
evaluación; no toca el resto del expediente. Registrar la evaluación es el
ejecutor real del bloque `interview` del workflow: completa el paso activo
si su `interview_type` coincide con la entrevista evaluada.
"""
from __future__ import annotations

import builtins
from decimal import Decimal
from uuid import UUID

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security.keycloak import Role
from app.modules.ai.queue import JobQueuePort
from app.modules.candidates.exceptions import CandidateNotFoundError
from app.modules.candidates.models import Candidate, CandidateNote, CandidateState, StateTrigger
from app.modules.candidates.repository import CandidateRepository
from app.modules.candidates.transitions import apply_forward_transition
from app.modules.interviews.exceptions import (
    EvaluationExistsError,
    EvaluationNotFoundError,
    InterviewNotEvaluableError,
    InterviewNotFoundError,
    InterviewNotScheduledError,
    InvalidInterviewerError,
)
from app.modules.interviews.models import (
    Interview,
    InterviewEvaluation,
    InterviewKind,
    InterviewStatus,
    Recommendation,
)
from app.modules.interviews.repository import EvaluationRepository, InterviewRepository
from app.modules.interviews.schemas import (
    EvaluationCreate,
    InterviewCreate,
    InterviewUpdate,
    compute_overall_score,
)
from app.modules.messaging.models import MessageTrigger
from app.modules.messaging.service import MessageService
from app.modules.rules.engine import RulesEngine
from app.modules.users.models import AppUser, UserStatus
from app.modules.users.repository import UserRepository
from app.modules.workflows.engine import WorkflowEngine, complete_matching_step
from app.modules.workflows.exceptions import WorkflowInstanceNotFoundError
from app.modules.workflows.models import BlockType, WorkflowInstanceStatus, WorkflowStepStatus

logger = structlog.get_logger(__name__)

_STAFF_ROLES = {Role.TENANT_ADMIN, Role.RH}

_STATE_BY_KIND = {
    InterviewKind.HR: CandidateState.HR_INTERVIEW,
    InterviewKind.TECHNICAL: CandidateState.TECHNICAL_INTERVIEW,
}

_RESCHEDULE_FIELDS = {"scheduled_at", "duration_minutes", "meeting_provider", "meeting_url", "location"}

_KIND_LABELS = {InterviewKind.HR: "RH", InterviewKind.TECHNICAL: "técnica"}

_RECOMMENDATION_LABELS = {
    Recommendation.STRONG_YES: "totalmente a favor de contratar",
    Recommendation.YES: "a favor de contratar",
    Recommendation.NEUTRAL: "neutral",
    Recommendation.NO: "en contra de contratar",
    Recommendation.STRONG_NO: "totalmente en contra de contratar",
}


def _evaluation_note_body(
    interview: Interview, evaluator: AppUser, data: EvaluationCreate, overall_score: Decimal
) -> str:
    """Nota interna a partir de la evaluación: queda en el timeline del
    candidato y, al ser una `CandidateNote` más, se incluye sin cambios en
    `app.modules.ai.service._render_notes` la próxima vez que se corra el
    análisis de IA — no requiere tocar el módulo de IA."""
    lines = [
        f"Evaluación de entrevista {_KIND_LABELS[interview.kind]} por {evaluator.full_name}: "
        f"{_RECOMMENDATION_LABELS[data.recommendation]} (puntaje {overall_score}/100).",
    ]
    if data.strengths:
        lines.append(f"Fortalezas: {data.strengths}")
    if data.weaknesses:
        lines.append(f"Áreas de mejora: {data.weaknesses}")
    if data.comments:
        lines.append(f"Comentarios: {data.comments}")
    return "\n".join(lines)


class InterviewService:
    def __init__(self, session: AsyncSession, queue: JobQueuePort | None = None) -> None:
        self._session = session
        self._interviews = InterviewRepository(session)
        self._evaluations = EvaluationRepository(session)
        self._candidates = CandidateRepository(session)
        self._users = UserRepository(session)
        self._queue = queue

    # ------------------------------------------------------------------ #
    # Agenda (staff)
    # ------------------------------------------------------------------ #

    async def schedule(
        self, tenant_id: UUID, actor: AppUser, candidate_id: UUID, data: InterviewCreate
    ) -> Interview:
        candidate = await self._candidates.get(tenant_id, candidate_id)
        if candidate is None:
            raise CandidateNotFoundError()
        interviewer = await self._users.get(tenant_id, data.interviewer_id)
        if interviewer is None or interviewer.status != UserStatus.ACTIVE:
            raise InvalidInterviewerError("interviewer does not exist or is inactive")

        interview = await self._interviews.add(
            Interview(
                tenant_id=tenant_id,
                candidate_id=candidate_id,
                vacancy_id=candidate.vacancy_id,
                interviewer_id=interviewer.id,
                scheduled_by=actor.id,
                **data.model_dump(exclude={"interviewer_id"}),
            )
        )
        apply_forward_transition(
            self._candidates,
            candidate,
            _STATE_BY_KIND[data.kind],
            trigger=StateTrigger.MANUAL,
            changed_by=actor.id,
            comment=f"Entrevista {data.kind.value} agendada con {interviewer.full_name}",
        )
        logger.info(
            "interview_scheduled",
            interview_id=str(interview.id),
            candidate_id=str(candidate_id),
            interviewer_id=str(interviewer.id),
            kind=data.kind.value,
        )
        await self._notify_interview(
            candidate,
            interview,
            template_code="interview_scheduled",
            default_name="Entrevista agendada",
            default_subject="Tu entrevista ha sido agendada",
            default_body=(
                "Hola $candidate_name,\n\n"
                "Se agendó tu entrevista para el proceso de $vacancy_title:\n\n"
                "Fecha y hora: $scheduled_at\n"
                "Duración: $duration_minutes minutos\n"
                "Ubicación: $location\n"
                "Enlace: $meeting_url\n"
                "Notas: $notes\n\nSaludos."
            ),
        )
        return interview

    async def list_by_candidate(
        self, tenant_id: UUID, candidate_id: UUID
    ) -> builtins.list[Interview]:
        if await self._candidates.get(tenant_id, candidate_id) is None:
            raise CandidateNotFoundError()
        return await self._interviews.list_by_candidate(tenant_id, candidate_id)

    async def update(
        self, tenant_id: UUID, interview_id: UUID, data: InterviewUpdate
    ) -> Interview:
        interview = await self._get_or_raise(tenant_id, interview_id)
        if interview.status != InterviewStatus.SCHEDULED:
            raise InterviewNotScheduledError(interview.status.value)
        changes = data.model_dump(exclude_unset=True)
        for field, value in changes.items():
            setattr(interview, field, value)
        await self._interviews.flush()

        if _RESCHEDULE_FIELDS & changes.keys():
            candidate = await self._candidates.get(tenant_id, interview.candidate_id)
            if candidate is not None:
                await self._notify_interview(
                    candidate,
                    interview,
                    template_code="interview_rescheduled",
                    default_name="Entrevista reagendada",
                    default_subject="Tu entrevista fue reagendada",
                    default_body=(
                        "Hola $candidate_name,\n\n"
                        "Tu entrevista del proceso de $vacancy_title fue "
                        "reagendada:\n\n"
                        "Nueva fecha y hora: $scheduled_at\n"
                        "Duración: $duration_minutes minutos\n"
                        "Ubicación: $location\n"
                        "Enlace: $meeting_url\n"
                        "Notas: $notes\n\nSaludos."
                    ),
                )
        return interview

    async def cancel(self, tenant_id: UUID, actor: AppUser, interview_id: UUID) -> Interview:
        interview = await self.get_visible(tenant_id, actor, interview_id)
        return await self._close(tenant_id, interview, InterviewStatus.CANCELLED)

    async def mark_no_show(self, tenant_id: UUID, actor: AppUser, interview_id: UUID) -> Interview:
        interview = await self.get_visible(tenant_id, actor, interview_id)
        return await self._close(tenant_id, interview, InterviewStatus.NO_SHOW)

    async def _close(
        self, tenant_id: UUID, interview: Interview, status: InterviewStatus
    ) -> Interview:
        if interview.status != InterviewStatus.SCHEDULED:
            raise InterviewNotScheduledError(interview.status.value)
        interview.status = status
        await self._interviews.flush()
        logger.info(
            "interview_closed", interview_id=str(interview.id), status=status.value
        )
        if status == InterviewStatus.CANCELLED:
            candidate = await self._candidates.get(tenant_id, interview.candidate_id)
            if candidate is not None:
                await self._notify_interview(
                    candidate,
                    interview,
                    template_code="interview_cancelled",
                    default_name="Entrevista cancelada",
                    default_subject="Tu entrevista fue cancelada",
                    default_body=(
                        "Hola $candidate_name,\n\n"
                        "Tu entrevista del proceso de $vacancy_title, agendada "
                        "para $scheduled_at, fue cancelada. Nos pondremos en "
                        "contacto si se reagenda.\n\nSaludos."
                    ),
                )
        return interview

    # ------------------------------------------------------------------ #
    # Vista del entrevistador
    # ------------------------------------------------------------------ #

    async def list_mine(self, tenant_id: UUID, actor: AppUser) -> builtins.list[Interview]:
        return await self._interviews.list_by_interviewer(tenant_id, actor.id)

    async def get_visible(
        self, tenant_id: UUID, actor: AppUser, interview_id: UUID
    ) -> Interview:
        """Staff ve cualquier entrevista; un interviewer solo las suyas
        (misma respuesta 404 para no revelar existencia)."""
        interview = await self._get_or_raise(tenant_id, interview_id)
        if actor.role not in _STAFF_ROLES and interview.interviewer_id != actor.id:
            raise InterviewNotFoundError()
        return interview

    # ------------------------------------------------------------------ #
    # Evaluación (ejecutor del bloque `interview` del workflow)
    # ------------------------------------------------------------------ #

    async def evaluate(
        self, tenant_id: UUID, actor: AppUser, interview_id: UUID, data: EvaluationCreate
    ) -> InterviewEvaluation:
        interview = await self.get_visible(tenant_id, actor, interview_id)
        if interview.status not in (InterviewStatus.SCHEDULED, InterviewStatus.COMPLETED):
            raise InterviewNotEvaluableError(interview.status.value)
        if await self._evaluations.exists_for_evaluator(tenant_id, interview.id, actor.id):
            raise EvaluationExistsError()

        overall = compute_overall_score(data.scores)
        evaluation = await self._evaluations.add(
            InterviewEvaluation(
                tenant_id=tenant_id,
                interview_id=interview.id,
                evaluator_id=actor.id,
                scores=dict(data.scores),
                overall_score=overall,
                recommendation=data.recommendation,
                strengths=data.strengths,
                weaknesses=data.weaknesses,
                comments=data.comments,
            )
        )
        interview.status = InterviewStatus.COMPLETED

        await self._candidates.add_note(
            CandidateNote(
                tenant_id=tenant_id,
                candidate_id=interview.candidate_id,
                author_id=actor.id,
                body=_evaluation_note_body(interview, actor, data, overall),
            )
        )

        if await self._matches_active_interview_step(tenant_id, interview):
            await complete_matching_step(
                self._session,
                tenant_id,
                interview.candidate_id,
                block_type=BlockType.INTERVIEW,
                score=float(overall),
                comment=f"Entrevista {interview.kind.value} evaluada",
            )
        candidate = await self._candidates.get(tenant_id, interview.candidate_id)
        if candidate is not None:
            await RulesEngine(self._session, queue=self._queue).on_state_changed(candidate)

        logger.info(
            "interview_evaluated",
            interview_id=str(interview.id),
            evaluator_id=str(actor.id),
            overall_score=str(overall),
            recommendation=data.recommendation.value,
        )
        return evaluation

    async def list_evaluations(
        self, tenant_id: UUID, actor: AppUser, interview_id: UUID
    ) -> builtins.list[InterviewEvaluation]:
        interview = await self.get_visible(tenant_id, actor, interview_id)
        return await self._evaluations.list_by_interview(tenant_id, interview.id)

    async def get_my_evaluation(
        self, tenant_id: UUID, actor: AppUser, interview_id: UUID
    ) -> InterviewEvaluation | None:
        interview = await self.get_visible(tenant_id, actor, interview_id)
        return await self._evaluations.get_by_evaluator(tenant_id, interview.id, actor.id)

    async def update_evaluation(
        self, tenant_id: UUID, actor: AppUser, interview_id: UUID, data: EvaluationCreate
    ) -> InterviewEvaluation:
        """Corrige la propia evaluación ya enviada (criterios, recomendación,
        comentarios). No repite los efectos de captura inicial (nota del
        candidato, avance de workflow): esos ya ocurrieron una vez."""
        interview = await self.get_visible(tenant_id, actor, interview_id)
        evaluation = await self._evaluations.get_by_evaluator(tenant_id, interview.id, actor.id)
        if evaluation is None:
            raise EvaluationNotFoundError()

        evaluation.scores = dict(data.scores)
        evaluation.overall_score = compute_overall_score(data.scores)
        evaluation.recommendation = data.recommendation
        evaluation.strengths = data.strengths
        evaluation.weaknesses = data.weaknesses
        evaluation.comments = data.comments
        await self._interviews.flush()

        logger.info(
            "interview_evaluation_updated",
            interview_id=str(interview.id),
            evaluator_id=str(actor.id),
            overall_score=str(evaluation.overall_score),
            recommendation=data.recommendation.value,
        )
        return evaluation

    # ------------------------------------------------------------------ #
    # Internos
    # ------------------------------------------------------------------ #

    async def _get_or_raise(self, tenant_id: UUID, interview_id: UUID) -> Interview:
        interview = await self._interviews.get(tenant_id, interview_id)
        if interview is None:
            raise InterviewNotFoundError()
        return interview

    async def _notify_interview(
        self,
        candidate: Candidate,
        interview: Interview,
        *,
        template_code: str,
        default_name: str,
        default_subject: str,
        default_body: str,
    ) -> None:
        try:
            await MessageService(self._session).queue_system_notification(
                candidate,
                template_code=template_code,
                default_name=default_name,
                default_subject=default_subject,
                default_body=default_body,
                trigger=MessageTrigger.MANUAL,
                variables={
                    "scheduled_at": interview.scheduled_at.isoformat(),
                    "duration_minutes": str(interview.duration_minutes),
                    "location": interview.location or "",
                    "meeting_url": interview.meeting_url or "",
                    "notes": interview.notes or "",
                    "interview_kind": interview.kind.value,
                },
            )
        except Exception:
            logger.warning(
                "interview_notification_failed",
                candidate_id=str(candidate.id),
                interview_id=str(interview.id),
                template_code=template_code,
                exc_info=True,
            )

    async def _matches_active_interview_step(
        self, tenant_id: UUID, interview: Interview
    ) -> bool:
        """El paso activo debe ser un bloque `interview` del MISMO tipo:
        evaluar la entrevista de RH no debe completar el paso de la técnica."""
        engine = WorkflowEngine(self._session)
        try:
            instance, steps = await engine.get_instance(tenant_id, interview.candidate_id)
        except WorkflowInstanceNotFoundError:
            return False
        if instance.status != WorkflowInstanceStatus.ACTIVE:
            return False
        step = next(
            (
                s
                for s in steps
                if s.position == instance.current_position
                and s.status == WorkflowStepStatus.ACTIVE
            ),
            None,
        )
        if step is None or step.block_type != BlockType.INTERVIEW:
            return False
        return str(step.config.get("interview_type", "hr")) == interview.kind.value
