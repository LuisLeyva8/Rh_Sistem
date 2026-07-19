"""Portal del candidato: canje del enlace mágico, aplicación del
psicométrico y del examen técnico. Aquí se conectan los ejecutores reales de
los bloques `psychometric_test` y `technical_exam` del workflow: al quedar
el resultado se avanza el paso automáticamente vía `complete_matching_step`,
respetando `passing_score` de la config.
"""
from datetime import UTC, datetime

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security.keycloak import Role
from app.modules.ai.queue import JobQueuePort
from app.modules.candidate_portal.exceptions import InvalidMagicLinkError
from app.modules.candidate_portal.models import TokenPurpose
from app.modules.candidate_portal.schemas import (
    ExchangeResponse,
    PsychometricView,
    SubmitAnswersRequest,
    SubmitAnswersResponse,
    SubmitExamAnswersRequest,
    SubmitExamAnswersResponse,
    TechnicalExamView,
)
from app.modules.candidate_portal.security import CandidateAuth, issue_candidate_jwt
from app.modules.candidate_portal.tokens import TokenRepository, is_token_valid
from app.modules.candidates.models import Candidate, CandidateState, StateTrigger
from app.modules.candidates.repository import CandidateRepository
from app.modules.candidates.transitions import apply_forward_transition
from app.modules.exams.exceptions import ExamResultNotFoundError, ExamResultNotPendingError
from app.modules.exams.grading import apply_graded_effects, finalize_graded_result
from app.modules.exams.models import ExamResult, ExamResultStatus
from app.modules.exams.questions import (
    open_questions,
    sanitize_exam_questions,
    score_multiple_choice,
    validate_answers,
)
from app.modules.exams.repository import ExamResultRepository
from app.modules.messaging.models import MessageTrigger
from app.modules.messaging.service import MessageService
from app.modules.proctoring.service import (
    close_session_for_psychometric_result,
    close_session_for_result,
)
from app.modules.psychometrics.exceptions import ResultNotFoundError, ResultNotPendingError
from app.modules.psychometrics.models import ResultStatus
from app.modules.psychometrics.repository import PsychometricResultRepository
from app.modules.psychometrics.scoring import compute_score, sanitize_questions
from app.modules.rules.engine import RulesEngine
from app.modules.tenants.models import TenantTextSize, TenantThemeStyle
from app.modules.tenants.repository import TenantRepository
from app.modules.users.repository import UserRepository
from app.modules.workflows.engine import complete_matching_step
from app.modules.workflows.models import BlockType

logger = structlog.get_logger(__name__)


class PortalService:
    def __init__(self, session: AsyncSession, queue: JobQueuePort | None = None) -> None:
        self._session = session
        self._queue = queue
        self._tokens = TokenRepository(session)
        self._candidates = CandidateRepository(session)
        self._results = PsychometricResultRepository(session)
        self._exam_results = ExamResultRepository(session)
        self._tenants = TenantRepository(session)

    async def exchange(self, raw_token: str) -> ExchangeResponse:
        """Canjea el enlace mágico por un JWT corto. Corre con sesión de
        plataforma: el token llega sin contexto de tenant."""
        token = await self._tokens.get_by_raw_token(raw_token)
        if token is None or not is_token_valid(token):
            raise InvalidMagicLinkError()
        candidate = await self._candidates.get(token.tenant_id, token.candidate_id)
        if candidate is None:
            raise InvalidMagicLinkError()
        if token.used_at is None:
            token.used_at = datetime.now(UTC)

        tenant = await self._tenants.get(token.tenant_id)

        encoded, ttl_seconds = issue_candidate_jwt(
            candidate_id=candidate.id,
            tenant_id=token.tenant_id,
            token_id=token.id,
            resource_id=token.resource_id,
            purpose=token.purpose,
        )
        logger.info(
            "portal_token_exchanged",
            token_id=str(token.id),
            candidate_id=str(candidate.id),
            purpose=token.purpose.value,
        )
        return ExchangeResponse(
            access_token=encoded,
            expires_in=ttl_seconds,
            purpose=token.purpose,
            candidate_name=candidate.full_name,
            theme_style=tenant.theme_style if tenant else TenantThemeStyle.MINIMALISM,
            text_size=tenant.text_size if tenant else TenantTextSize.MEDIUM,
            primary_color=tenant.primary_color if tenant else None,
            secondary_color=tenant.secondary_color if tenant else None,
            title_color=tenant.title_color if tenant else None,
            subtitle_color=tenant.subtitle_color if tenant else None,
            button_text_color=tenant.button_text_color if tenant else None,
            input_text_color=tenant.input_text_color if tenant else None,
        )

    async def _validated_token(self, auth: CandidateAuth) -> None:
        """El JWT es corto, pero la revocación manda: se re-verifica la fila
        del token en cada request del portal."""
        token = await self._tokens.get(auth.tenant_id, auth.token_id)
        if token is None or not is_token_valid(token):
            raise InvalidMagicLinkError()

    async def _notify_staff_result_ready(
        self,
        candidate: Candidate,
        *,
        template_code: str,
        default_name: str,
        default_subject: str,
        variables: dict[str, str],
    ) -> None:
        """Avisa a todo tenant_admin/RH del tenant que un resultado quedó
        listo — el candidato nunca ve su score, así que quien lo espera es
        el staff, no él."""
        staff = await UserRepository(self._session).list_by_roles(
            candidate.tenant_id, [Role.TENANT_ADMIN, Role.RH]
        )
        message_service = MessageService(self._session)
        for user in staff:
            try:
                await message_service.queue_system_notification(
                    candidate,
                    template_code=template_code,
                    default_name=default_name,
                    default_subject=default_subject,
                    default_body=(
                        "El candidato $candidate_name completó '$test_name' "
                        "en $vacancy_title con score $score.\n\n"
                        "Revisa el expediente para continuar el proceso."
                    ),
                    trigger=MessageTrigger.MANUAL,
                    variables=variables,
                    recipient_override=user.email,
                )
            except Exception:
                logger.warning(
                    "result_ready_notification_failed",
                    candidate_id=str(candidate.id),
                    template_code=template_code,
                    recipient=user.email,
                    exc_info=True,
                )

    # ------------------------------------------------------------------ #
    # Psicométrico
    # ------------------------------------------------------------------ #

    async def get_psychometric(self, auth: CandidateAuth) -> PsychometricView:
        await self._validated_token(auth)
        if auth.purpose != TokenPurpose.PSYCHOMETRIC_TEST or auth.resource_id is None:
            raise ResultNotFoundError()
        result = await self._results.get(auth.tenant_id, auth.resource_id)
        if result is None:
            raise ResultNotFoundError()
        pending = result.status == ResultStatus.PENDING
        return PsychometricView(
            test_name=result.test_name,
            instructions=result.instructions,
            time_limit_minutes=result.time_limit_minutes,
            status=result.status,
            questions=sanitize_questions(result.questions_snapshot) if pending else None,
            completed_at=result.completed_at,
        )

    async def submit_answers(
        self, auth: CandidateAuth, data: SubmitAnswersRequest
    ) -> SubmitAnswersResponse:
        await self._validated_token(auth)
        if auth.purpose != TokenPurpose.PSYCHOMETRIC_TEST or auth.resource_id is None:
            raise ResultNotFoundError()
        result = await self._results.get(auth.tenant_id, auth.resource_id)
        if result is None:
            raise ResultNotFoundError()
        if result.status != ResultStatus.PENDING:
            raise ResultNotPendingError(result.status.value)

        score = compute_score(result.questions_snapshot, data.answers)
        now = datetime.now(UTC)
        result.answers = dict(data.answers)
        result.score = score
        result.status = ResultStatus.COMPLETED
        result.completed_at = now
        # Enviar la prueba cierra la sesión de proctoring (si existe) y
        # congela su índice de integridad, espejo del examen técnico.
        await close_session_for_psychometric_result(
            self._session, auth.tenant_id, result.id, self._queue
        )

        candidate = await self._candidates.get(auth.tenant_id, auth.candidate_id)
        if candidate is None:
            raise ResultNotFoundError()
        apply_forward_transition(
            self._candidates,
            candidate,
            CandidateState.PSYCHOMETRIC_DONE,
            trigger=StateTrigger.CANDIDATE,
            changed_by=None,
            comment=f"Psicométrico '{result.test_name}' completado por el candidato",
        )
        await complete_matching_step(
            self._session,
            auth.tenant_id,
            auth.candidate_id,
            block_type=BlockType.PSYCHOMETRIC_TEST,
            score=float(score),
            comment="Resultado psicométrico registrado",
        )
        # El score ya está persistido: las reglas pueden condicionar sobre
        # psychometric_score (ej. "score > 80 → examen técnico").
        await RulesEngine(self._session, queue=self._queue).on_state_changed(candidate)

        await self._notify_staff_result_ready(
            candidate,
            template_code="psychometric_result_ready",
            default_name="Resultado de psicométrico listo",
            default_subject="Resultado de psicométrico disponible: $candidate_name",
            variables={"test_name": result.test_name, "score": str(score)},
        )

        logger.info(
            "psychometric_submitted",
            result_id=str(result.id),
            candidate_id=str(candidate.id),
            score=str(score),
        )
        return SubmitAnswersResponse(status=result.status, completed_at=now)

    # ------------------------------------------------------------------ #
    # Examen técnico
    # ------------------------------------------------------------------ #

    async def _exam_result(self, auth: CandidateAuth) -> ExamResult:
        if auth.purpose != TokenPurpose.TECHNICAL_EXAM or auth.resource_id is None:
            raise ExamResultNotFoundError()
        result = await self._exam_results.get(auth.tenant_id, auth.resource_id)
        if result is None:
            raise ExamResultNotFoundError()
        return result

    async def get_technical_exam(self, auth: CandidateAuth) -> TechnicalExamView:
        await self._validated_token(auth)
        result = await self._exam_result(auth)
        pending = result.status == ExamResultStatus.PENDING
        return TechnicalExamView(
            exam_title=result.exam_title,
            time_limit_minutes=result.time_limit_minutes,
            status=result.status,
            questions=sanitize_exam_questions(result.questions_snapshot) if pending else None,
            submitted_at=result.submitted_at,
        )

    async def submit_exam_answers(
        self, auth: CandidateAuth, data: SubmitExamAnswersRequest
    ) -> SubmitExamAnswersResponse:
        """Opción múltiple se califica en línea; con preguntas abiertas el
        resultado queda `submitted` y la calificación IA corre en el worker."""
        await self._validated_token(auth)
        result = await self._exam_result(auth)
        if result.status != ExamResultStatus.PENDING:
            raise ExamResultNotPendingError(result.status.value)

        questionnaire = validate_answers(result.questions_snapshot, data.answers)
        now = datetime.now(UTC)
        result.answers = dict(data.answers)
        result.submitted_at = now
        # Enviar el examen cierra la sesión de proctoring (si existe) y
        # congela su índice de integridad.
        await close_session_for_result(self._session, auth.tenant_id, result.id, self._queue)

        if open_questions(questionnaire):
            result.status = ExamResultStatus.SUBMITTED
            if self._queue is not None:
                await self._queue.enqueue(
                    "grade_exam_result",
                    tenant_id=str(auth.tenant_id),
                    result_id=str(result.id),
                )
        else:
            detail, earned = score_multiple_choice(questionnaire, data.answers)
            finalize_graded_result(result, detail, earned, questionnaire.max_points())
            candidate = await self._candidates.get(auth.tenant_id, auth.candidate_id)
            if candidate is None:
                raise ExamResultNotFoundError()
            await apply_graded_effects(self._session, candidate, result)

        logger.info(
            "technical_exam_submitted",
            result_id=str(result.id),
            candidate_id=str(auth.candidate_id),
            status=result.status.value,
        )
        return SubmitExamAnswersResponse(status=result.status, submitted_at=now)
