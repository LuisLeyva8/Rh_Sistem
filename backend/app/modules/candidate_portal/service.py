"""Portal del candidato: canje del enlace mágico y aplicación del
psicométrico. Aquí se conecta el ejecutor real del bloque `psychometric_test`
del workflow (Fase 4 lo dejó como paso manual): al registrar el resultado se
avanza el paso automáticamente, respetando `passing_score` de la config.
"""
from datetime import UTC, datetime

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.candidate_portal.exceptions import InvalidMagicLinkError
from app.modules.candidate_portal.schemas import (
    ExchangeResponse,
    PsychometricView,
    SubmitAnswersRequest,
    SubmitAnswersResponse,
)
from app.modules.candidate_portal.security import CandidateAuth, issue_candidate_jwt
from app.modules.candidate_portal.tokens import TokenRepository, is_token_valid
from app.modules.candidates.models import CandidateState, StateTrigger
from app.modules.candidates.repository import CandidateRepository
from app.modules.candidates.transitions import apply_forward_transition
from app.modules.psychometrics.exceptions import ResultNotFoundError, ResultNotPendingError
from app.modules.psychometrics.models import ResultStatus
from app.modules.psychometrics.repository import PsychometricResultRepository
from app.modules.psychometrics.scoring import compute_score, sanitize_questions
from app.modules.rules.engine import RulesEngine
from app.modules.workflows.engine import WorkflowEngine
from app.modules.workflows.exceptions import WorkflowInstanceNotFoundError
from app.modules.workflows.models import BlockType, WorkflowInstanceStatus, WorkflowStepStatus

logger = structlog.get_logger(__name__)


class PortalService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._tokens = TokenRepository(session)
        self._candidates = CandidateRepository(session)
        self._results = PsychometricResultRepository(session)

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
        )

    async def _validated_token(self, auth: CandidateAuth) -> None:
        """El JWT es corto, pero la revocación manda: se re-verifica la fila
        del token en cada request del portal."""
        token = await self._tokens.get(auth.tenant_id, auth.token_id)
        if token is None or not is_token_valid(token):
            raise InvalidMagicLinkError()

    async def get_psychometric(self, auth: CandidateAuth) -> PsychometricView:
        await self._validated_token(auth)
        if auth.resource_id is None:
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
        if auth.resource_id is None:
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
        await self._advance_workflow_step(auth, score)
        # El score ya está persistido: las reglas pueden condicionar sobre
        # psychometric_score (ej. "score > 80 → examen técnico").
        await RulesEngine(self._session).on_state_changed(candidate)

        logger.info(
            "psychometric_submitted",
            result_id=str(result.id),
            candidate_id=str(candidate.id),
            score=str(score),
        )
        return SubmitAnswersResponse(status=result.status, completed_at=now)

    async def _advance_workflow_step(self, auth: CandidateAuth, score: object) -> None:
        """Si el paso activo del workflow es el psicométrico, se completa
        solo. Con `passing_score` en la config y score insuficiente, el paso
        queda activo: la decisión (rechazar o avanzar) es del RH."""
        engine = WorkflowEngine(self._session)
        try:
            instance, steps = await engine.get_instance(auth.tenant_id, auth.candidate_id)
        except WorkflowInstanceNotFoundError:
            return
        if instance.status != WorkflowInstanceStatus.ACTIVE:
            return
        step = next(
            (
                s
                for s in steps
                if s.position == instance.current_position
                and s.status == WorkflowStepStatus.ACTIVE
            ),
            None,
        )
        if step is None or step.block_type != BlockType.PSYCHOMETRIC_TEST:
            return
        passing = step.config.get("passing_score")
        if passing is not None and float(str(score)) < float(passing):
            logger.info(
                "workflow_step_kept_active_below_passing_score",
                candidate_id=str(auth.candidate_id),
                score=str(score),
                passing_score=passing,
            )
            return
        await engine.advance(
            auth.tenant_id,
            auth.candidate_id,
            actor_id=None,
            comment="Resultado psicométrico registrado",
        )
