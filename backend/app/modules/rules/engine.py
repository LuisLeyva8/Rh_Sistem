"""Motor de reglas: condición JSONB → acción.

Puntos de evaluación:
- `on_state_changed`: tras cada transición manual de estado (lo invoca
  CandidateService). Las transiciones que la propia regla provoca llevan
  trigger `rule` y NO re-disparan reglas (sin cascadas).
- `run_schedule_rules`: cron horario del worker arq para reglas temporales.

Dedupe: cada regla se ejecuta a lo más una vez por candidato (la bitácora
`rule_execution_log` es la marca). Los errores de una regla se registran y
no interrumpen la operación que la disparó.
"""
from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.ai.queue import JobQueuePort
from app.modules.candidates.models import Candidate, CandidateStateHistory, StateTrigger
from app.modules.candidates.repository import CandidateRepository
from app.modules.candidates.state_machine import TERMINAL_STATES, validate_transition
from app.modules.exams.repository import ExamResultRepository
from app.modules.messaging.exceptions import MessageTemplateNotFoundError, NoRecipientError
from app.modules.messaging.models import MessageTrigger
from app.modules.messaging.service import MessageService
from app.modules.psychometrics.repository import PsychometricResultRepository
from app.modules.rules.conditions import build_context, condition_adapter, evaluate_condition
from app.modules.rules.models import Rule, RuleEventType, RuleExecutionLog, RuleOutcome
from app.modules.rules.repository import RuleRepository
from app.modules.rules.schemas import (
    AdvanceWorkflowAction,
    AnalyzeCvAction,
    SendMessageAction,
    TransitionStateAction,
    action_adapter,
)
from app.modules.workflows.engine import WorkflowEngine
from app.modules.workflows.exceptions import (
    WorkflowInstanceNotFoundError,
    WorkflowNotAdvanceableError,
)

logger = structlog.get_logger(__name__)


class RulesEngine:
    def __init__(
        self,
        session: AsyncSession,
        workflow_engine: WorkflowEngine | None = None,
        queue: JobQueuePort | None = None,
    ) -> None:
        self._session = session
        self._rules = RuleRepository(session)
        self._candidates = CandidateRepository(session)
        self._psychometric_results = PsychometricResultRepository(session)
        self._exam_results = ExamResultRepository(session)
        self._workflows = workflow_engine or WorkflowEngine(session)
        self._queue = queue

    async def on_state_changed(self, candidate: Candidate) -> None:
        rules = await self._rules.list_active(candidate.tenant_id, RuleEventType.STATE_CHANGED)
        for rule in rules:
            await self._evaluate_and_execute(rule, candidate)

    async def run_schedule_rules(self, tenant_id: UUID) -> int:
        """Evalúa las reglas temporales del tenant contra sus candidatos
        activos. Devuelve cuántas ejecuciones se registraron."""
        executed = 0
        rules = await self._rules.list_active(tenant_id, RuleEventType.SCHEDULE)
        for rule in rules:
            candidates = await self._rules.list_open_candidates(tenant_id, rule.vacancy_id)
            for candidate in candidates:
                if await self._evaluate_and_execute(rule, candidate):
                    executed += 1
        return executed

    async def _evaluate_and_execute(self, rule: Rule, candidate: Candidate) -> bool:
        if rule.vacancy_id is not None and rule.vacancy_id != candidate.vacancy_id:
            return False
        if await self._rules.has_execution(rule.id, candidate.id):
            return False

        score = await self._psychometric_results.latest_completed_score(
            candidate.tenant_id, candidate.id
        )
        exam_score = await self._exam_results.latest_graded_score(
            candidate.tenant_id, candidate.id
        )
        context = build_context(
            candidate,
            psychometric_score=float(score) if score is not None else None,
            technical_exam_score=float(exam_score) if exam_score is not None else None,
        )
        condition = condition_adapter.validate_python(rule.condition)
        if not evaluate_condition(condition, context):
            return False

        outcome, detail = await self._execute_action(rule, candidate)
        self._rules.add_log(
            RuleExecutionLog(
                tenant_id=rule.tenant_id,
                rule_id=rule.id,
                candidate_id=candidate.id,
                outcome=outcome,
                detail=detail,
            )
        )
        await self._rules.flush()
        logger.info(
            "rule_executed",
            rule_id=str(rule.id),
            candidate_id=str(candidate.id),
            outcome=outcome.value,
            detail=detail,
        )
        return True

    async def _execute_action(
        self, rule: Rule, candidate: Candidate
    ) -> tuple[RuleOutcome, str | None]:
        action = action_adapter.validate_python(rule.action)
        try:
            if isinstance(action, TransitionStateAction):
                return self._transition(rule, candidate, action)
            if isinstance(action, AdvanceWorkflowAction):
                return await self._advance_workflow(rule, candidate)
            if isinstance(action, AnalyzeCvAction):
                return await self._analyze_cv(candidate)
            if isinstance(action, SendMessageAction):
                return await self._send_message(candidate, action)
            return RuleOutcome.ERROR, "unknown action type"
        except Exception as exc:  # noqa: BLE001 - una regla rota no debe tumbar el request
            logger.warning(
                "rule_action_failed", rule_id=str(rule.id), error=exc.__class__.__name__
            )
            return RuleOutcome.ERROR, f"{exc.__class__.__name__}: {exc}"

    def _transition(
        self, rule: Rule, candidate: Candidate, action: TransitionStateAction
    ) -> tuple[RuleOutcome, str | None]:
        if candidate.state in TERMINAL_STATES or candidate.state == action.to_state:
            return RuleOutcome.SKIPPED, f"candidate already in {candidate.state.value}"
        validate_transition(candidate.state, action.to_state)

        from_state = candidate.state
        candidate.state = action.to_state
        candidate.state_updated_at = datetime.now(UTC)
        self._candidates.add_history(
            CandidateStateHistory(
                tenant_id=candidate.tenant_id,
                candidate_id=candidate.id,
                from_state=from_state,
                to_state=action.to_state,
                changed_by=None,
                trigger=StateTrigger.RULE,
                comment=f"Regla '{rule.name}'",
            )
        )
        return RuleOutcome.SUCCESS, f"{from_state.value} → {action.to_state.value}"

    async def _send_message(
        self, candidate: Candidate, action: SendMessageAction
    ) -> tuple[RuleOutcome, str | None]:
        """Encola el mensaje en el outbox (Fase 8): plantilla inexistente o
        candidato sin contacto quedan en la bitácora como `skipped`. El
        canal lo define la plantilla."""
        try:
            message = await MessageService(self._session).queue_from_template(
                candidate,
                template_code=action.template_code,
                trigger=MessageTrigger.RULE,
            )
        except (MessageTemplateNotFoundError, NoRecipientError) as exc:
            return RuleOutcome.SKIPPED, exc.message
        return (
            RuleOutcome.SUCCESS,
            f"message '{action.template_code}' queued via {message.channel.value}",
        )

    async def _analyze_cv(self, candidate: Candidate) -> tuple[RuleOutcome, str | None]:
        """Encola `analyze_candidate_cv` (mismo job del upload de CV o del
        botón manual): sin CV o candidato ya analizado, el worker lo
        resuelve sin error, igual que esas otras dos vías."""
        if self._queue is None:
            return RuleOutcome.SKIPPED, "job queue not configured"
        await self._queue.enqueue(
            "analyze_candidate_cv",
            tenant_id=str(candidate.tenant_id),
            candidate_id=str(candidate.id),
        )
        return RuleOutcome.SUCCESS, "cv analysis queued"

    async def _advance_workflow(
        self, rule: Rule, candidate: Candidate
    ) -> tuple[RuleOutcome, str | None]:
        try:
            await self._workflows.advance(
                candidate.tenant_id,
                candidate.id,
                actor_id=None,
                comment=f"Regla '{rule.name}'",
            )
        except (WorkflowInstanceNotFoundError, WorkflowNotAdvanceableError) as exc:
            return RuleOutcome.SKIPPED, exc.message
        return RuleOutcome.SUCCESS, "workflow advanced"
