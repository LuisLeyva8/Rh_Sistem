"""Exámenes técnicos: creación (la generación corre en el worker con IA),
biblioteca por vacante y asignación a candidatos con enlace mágico — mismo
patrón que la biblioteca psicométrica."""
from __future__ import annotations

import builtins
from uuid import UUID, uuid4

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.storage import StoragePort
from app.core.uploads import validate_file_signature
from app.modules.ai.queue import JobQueuePort
from app.modules.candidate_portal.models import TokenPurpose
from app.modules.candidate_portal.tokens import TokenRepository, build_magic_link
from app.modules.candidates.exceptions import CandidateNotFoundError
from app.modules.candidates.models import CandidateState, StateTrigger
from app.modules.candidates.repository import CandidateRepository
from app.modules.candidates.transitions import apply_forward_transition
from app.modules.documents.exceptions import FileTooLargeError, UnsupportedFileTypeError
from app.modules.exams.exceptions import (
    ExamNotEditableError,
    ExamNotFoundError,
    ExamNotReadyError,
    ExamResultNotFoundError,
    ExamResultNotPendingError,
    ExamResultNotPendingReviewError,
    ManualGradeMismatchError,
    PendingExamExistsError,
)
from app.modules.exams.grading import apply_graded_effects, finalize_graded_result
from app.modules.exams.models import (
    ExamResult,
    ExamResultStatus,
    ExamSource,
    ExamStatus,
    TechnicalExam,
)
from app.modules.exams.ocr import MAX_SCAN_BYTES, SCAN_CONTENT_TYPES
from app.modules.exams.questions import ExamQuestionnaire, open_questions, validate_exam_questions
from app.modules.exams.repository import ExamResultRepository, TechnicalExamRepository
from app.modules.exams.schemas import (
    ExamAssignmentRead,
    ExamCreate,
    ManualExamCreate,
    ManualGradeItem,
)
from app.modules.messaging.models import MessageTrigger
from app.modules.messaging.service import MessageService
from app.modules.users.models import AppUser
from app.modules.vacancies.exceptions import VacancyNotFoundError
from app.modules.vacancies.repository import VacancyRepository

logger = structlog.get_logger(__name__)


class ExamService:
    """Ciclo de vida del examen: se crea en `generating`, el worker lo llena
    con IA y lo deja `ready` (o `failed` con el detalle). Los manuales se
    crean listos de una vez, sin pasar por el worker."""

    def __init__(
        self,
        exams: TechnicalExamRepository,
        vacancies: VacancyRepository,
        queue: JobQueuePort,
        results: ExamResultRepository,
    ) -> None:
        self._exams = exams
        self._vacancies = vacancies
        self._queue = queue
        self._results = results

    async def create(
        self, tenant_id: UUID, actor: AppUser, vacancy_id: UUID, data: ExamCreate
    ) -> TechnicalExam:
        vacancy = await self._vacancies.get(tenant_id, vacancy_id)
        if vacancy is None:
            raise VacancyNotFoundError()
        exam = await self._exams.add(
            TechnicalExam(
                tenant_id=tenant_id,
                vacancy_id=vacancy_id,
                created_by=actor.id,
                title=f"Examen técnico: {vacancy.title}",
                question_count=data.question_count,
                time_limit_minutes=data.time_limit_minutes,
            )
        )
        await self._queue.enqueue(
            "generate_technical_exam", tenant_id=str(tenant_id), exam_id=str(exam.id)
        )
        logger.info(
            "technical_exam_queued",
            exam_id=str(exam.id),
            vacancy_id=str(vacancy_id),
            question_count=data.question_count,
        )
        return exam

    async def create_manual(
        self, tenant_id: UUID, actor: AppUser, vacancy_id: UUID, data: ManualExamCreate
    ) -> TechnicalExam:
        vacancy = await self._vacancies.get(tenant_id, vacancy_id)
        if vacancy is None:
            raise VacancyNotFoundError()
        questions = validate_exam_questions(
            [question.model_dump(mode="json") for question in data.questions]
        )
        exam = await self._exams.add(
            TechnicalExam(
                tenant_id=tenant_id,
                vacancy_id=vacancy_id,
                created_by=actor.id,
                title=data.title,
                description=data.description,
                source=ExamSource.MANUAL,
                status=ExamStatus.READY,
                question_count=len(questions),
                time_limit_minutes=data.time_limit_minutes,
                questions=questions,
            )
        )
        logger.info(
            "technical_exam_created_manual",
            exam_id=str(exam.id),
            vacancy_id=str(vacancy_id),
            question_count=len(questions),
        )
        return exam

    async def update_manual(
        self, tenant_id: UUID, exam_id: UUID, data: ManualExamCreate
    ) -> TechnicalExam:
        """Reemplaza título/descripción/preguntas. Aplica a exámenes manuales
        e IA por igual, mientras estén `ready` y sin candidatos asignados."""
        exam = await self.get(tenant_id, exam_id)
        if exam.status != ExamStatus.READY:
            raise ExamNotEditableError("not_ready")
        if await self._results.has_assignments(tenant_id, exam_id):
            raise ExamNotEditableError("has_assignments")

        questions = validate_exam_questions(
            [question.model_dump(mode="json") for question in data.questions]
        )
        exam.title = data.title
        exam.description = data.description
        exam.time_limit_minutes = data.time_limit_minutes
        exam.questions = questions
        exam.question_count = len(questions)
        await self._exams.flush()
        logger.info("technical_exam_updated_manual", exam_id=str(exam_id))
        return exam

    async def get(self, tenant_id: UUID, exam_id: UUID) -> TechnicalExam:
        exam = await self._exams.get(tenant_id, exam_id)
        if exam is None:
            raise ExamNotFoundError()
        return exam

    async def list_by_vacancy(
        self, tenant_id: UUID, vacancy_id: UUID, *, include_archived: bool = False
    ) -> builtins.list[TechnicalExam]:
        if await self._vacancies.get(tenant_id, vacancy_id) is None:
            raise VacancyNotFoundError()
        return await self._exams.list_by_vacancy(
            tenant_id, vacancy_id, include_archived=include_archived
        )

    async def archive(self, tenant_id: UUID, exam_id: UUID) -> TechnicalExam:
        """Saca el examen de la biblioteca; las aplicaciones ya asignadas
        conservan su snapshot y siguen su curso."""
        exam = await self.get(tenant_id, exam_id)
        exam.status = ExamStatus.ARCHIVED
        await self._exams.flush()
        logger.info("technical_exam_archived", exam_id=str(exam_id))
        return exam

    async def unarchive(self, tenant_id: UUID, exam_id: UUID) -> TechnicalExam:
        """Regresa el examen archivado a la biblioteca activa como `ready`."""
        exam = await self.get(tenant_id, exam_id)
        if exam.status != ExamStatus.ARCHIVED:
            raise ExamNotEditableError("not_archived")
        exam.status = ExamStatus.READY
        await self._exams.flush()
        logger.info("technical_exam_unarchived", exam_id=str(exam_id))
        return exam


class ExamAssignmentService:
    """Asignación de exámenes a candidatos con enlace mágico."""

    def __init__(
        self,
        exams: TechnicalExamRepository,
        results: ExamResultRepository,
        candidates: CandidateRepository,
        tokens: TokenRepository,
        message_service: MessageService | None = None,
    ) -> None:
        self._exams = exams
        self._results = results
        self._candidates = candidates
        self._tokens = tokens
        self._message_service = message_service

    async def assign(
        self,
        tenant_id: UUID,
        actor: AppUser,
        candidate_id: UUID,
        *,
        exam_id: UUID,
        expires_in_days: int,
    ) -> ExamAssignmentRead:
        """Congela las preguntas en el resultado, genera el enlace mágico y
        mueve al candidato a `technical_exam` si venía antes en el embudo.
        El token en claro solo existe en esta respuesta."""
        candidate = await self._candidates.get(tenant_id, candidate_id)
        if candidate is None:
            raise CandidateNotFoundError()
        exam = await self._exams.get(tenant_id, exam_id)
        if exam is None:
            raise ExamNotFoundError()
        if exam.status != ExamStatus.READY or exam.questions is None:
            raise ExamNotReadyError(exam.status.value)
        if await self._results.has_open(tenant_id, candidate_id, exam.id):
            raise PendingExamExistsError()

        result = await self._results.add(
            ExamResult(
                tenant_id=tenant_id,
                candidate_id=candidate_id,
                exam_id=exam.id,
                assigned_by=actor.id,
                exam_title=exam.title,
                time_limit_minutes=exam.time_limit_minutes,
                questions_snapshot=exam.questions,
            )
        )
        token, raw_token = await self._tokens.create(
            tenant_id=tenant_id,
            candidate_id=candidate_id,
            purpose=TokenPurpose.TECHNICAL_EXAM,
            resource_id=result.id,
            expires_in_days=expires_in_days,
            created_by=actor.id,
        )
        apply_forward_transition(
            self._candidates,
            candidate,
            CandidateState.TECHNICAL_EXAM,
            trigger=StateTrigger.MANUAL,
            changed_by=actor.id,
            comment=f"Examen técnico '{exam.title}' asignado",
        )
        logger.info(
            "technical_exam_assigned",
            result_id=str(result.id),
            candidate_id=str(candidate_id),
            exam_id=str(exam.id),
        )
        if self._message_service is not None:
            try:
                await self._message_service.queue_system_notification(
                    candidate,
                    template_code="technical_exam_assigned",
                    default_name="Examen técnico asignado",
                    default_subject="Tienes un examen técnico pendiente",
                    default_body=(
                        "Hola $candidate_name,\n\n"
                        "Te hemos asignado el examen técnico '$exam_title' "
                        "para el proceso de $vacancy_title. Contéstalo en el "
                        "siguiente enlace antes de $expires_at:\n\n$magic_link\n\n"
                        "Saludos."
                    ),
                    trigger=MessageTrigger.MANUAL,
                    variables={
                        "magic_link": build_magic_link(raw_token),
                        "exam_title": exam.title,
                        "expires_at": token.expires_at.isoformat(),
                    },
                )
            except Exception:
                logger.warning(
                    "technical_exam_assignment_notification_failed",
                    candidate_id=str(candidate_id),
                    result_id=str(result.id),
                    exc_info=True,
                )
        return ExamAssignmentRead(
            result_id=result.id,
            exam_id=exam.id,
            exam_title=exam.title,
            magic_link=build_magic_link(raw_token),
            token_expires_at=token.expires_at,
        )

    async def list_results(
        self, tenant_id: UUID, candidate_id: UUID
    ) -> builtins.list[ExamResult]:
        if await self._candidates.get(tenant_id, candidate_id) is None:
            raise CandidateNotFoundError()
        return await self._results.list_by_candidate(tenant_id, candidate_id)

    async def upload_scan(
        self,
        tenant_id: UUID,
        candidate_id: UUID,
        result_id: UUID,
        *,
        storage: StoragePort,
        queue: JobQueuePort,
        content_type: str,
        data: bytes,
    ) -> ExamResult:
        """Examen aplicado en papel: guarda el escaneo en el bucket de
        evidencias y encola el OCR (extrae respuestas y califica)."""
        result = await self._results.get(tenant_id, result_id)
        if result is None or result.candidate_id != candidate_id:
            raise ExamResultNotFoundError()
        if result.status != ExamResultStatus.PENDING:
            raise ExamResultNotPendingError(result.status.value)
        if content_type not in SCAN_CONTENT_TYPES:
            raise UnsupportedFileTypeError(content_type, list(SCAN_CONTENT_TYPES))
        if len(data) > MAX_SCAN_BYTES:
            raise FileTooLargeError(len(data), MAX_SCAN_BYTES)
        validate_file_signature(content_type, data)

        extensions = {"application/pdf": "pdf", "image/png": "png", "image/jpeg": "jpg"}
        key = f"{tenant_id}/exam-scans/{result_id}/{uuid4()}.{extensions[content_type]}"
        await storage.put_object(key, data, content_type)
        result.scan_object_key = key
        await self._results.flush()
        await queue.enqueue(
            "ocr_exam_scan", tenant_id=str(tenant_id), result_id=str(result_id)
        )
        logger.info(
            "exam_scan_uploaded", result_id=str(result_id), size_bytes=len(data)
        )
        return result

    async def cancel(
        self, tenant_id: UUID, candidate_id: UUID, result_id: UUID
    ) -> ExamResult:
        """Cancela una aplicación pendiente y revoca sus enlaces."""
        result = await self._results.get(tenant_id, result_id)
        if result is None or result.candidate_id != candidate_id:
            raise ExamResultNotFoundError()
        if result.status != ExamResultStatus.PENDING:
            raise ExamResultNotPendingError(result.status.value)
        result.status = ExamResultStatus.CANCELLED
        revoked = await self._tokens.revoke_for_resource(tenant_id, result.id)
        logger.info(
            "technical_exam_cancelled", result_id=str(result_id), tokens_revoked=revoked
        )
        return result


class ExamReviewService:
    """Bandeja de resultados que quedaron en `pending_review`: RH/tenant_admin
    califican a mano las abiertas con `grading_mode='human'` y el resultado
    se cierra por el mismo camino que la calificación automática."""

    def __init__(
        self,
        session: AsyncSession,
        results: ExamResultRepository,
        candidates: CandidateRepository,
    ) -> None:
        self._session = session
        self._results = results
        self._candidates = candidates

    async def list_pending_review(
        self, tenant_id: UUID
    ) -> builtins.list[tuple[ExamResult, str]]:
        return await self._results.list_pending_review(tenant_id)

    async def submit_manual_grades(
        self,
        tenant_id: UUID,
        result_id: UUID,
        grades: builtins.list[ManualGradeItem],
    ) -> ExamResult:
        result = await self._results.get(tenant_id, result_id)
        if result is None:
            raise ExamResultNotFoundError()
        if result.status != ExamResultStatus.PENDING_REVIEW:
            raise ExamResultNotPendingReviewError(result.status.value)
        candidate = await self._candidates.get(tenant_id, result.candidate_id)
        if candidate is None:
            raise CandidateNotFoundError()

        questionnaire = ExamQuestionnaire.model_validate(
            {"questions": result.questions_snapshot}
        )
        pending = {
            question.id: question
            for question in open_questions(questionnaire)
            if question.grading_mode == "human"
        }
        provided = {grade.question_id: grade for grade in grades}
        missing = sorted(set(pending) - set(provided))
        extra = sorted(set(provided) - set(pending))
        if missing or extra:
            raise ManualGradeMismatchError(missing, extra)

        detail = list(result.grading_detail or [])
        earned = sum(float(item["earned_points"]) for item in detail)
        for question_id, question in pending.items():
            grade = provided[question_id]
            points = min(max(grade.score, 0.0), question.points)
            earned += points
            detail.append(
                {
                    "question_id": question_id,
                    "kind": "open",
                    "earned_points": points,
                    "max_points": question.points,
                    "feedback": grade.feedback or "",
                    "graded_by": "human",
                }
            )

        finalize_graded_result(result, detail, earned, questionnaire.max_points())
        await apply_graded_effects(self._session, candidate, result)
        logger.info(
            "exam_manual_grading_completed",
            result_id=str(result_id),
            score=str(result.score),
        )
        return result
