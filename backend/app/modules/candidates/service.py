from __future__ import annotations

import builtins
from datetime import UTC, datetime
from uuid import UUID

import structlog
from sqlalchemy.exc import IntegrityError

from app.core.pagination import PageParams
from app.modules.candidates.exceptions import (
    CandidateNotFoundError,
    DuplicateCandidateError,
    VacancyNotOpenError,
)
from app.modules.candidates.models import (
    Candidate,
    CandidateNote,
    CandidateState,
    CandidateStateHistory,
    StateTrigger,
)
from app.modules.candidates.repository import CandidateRepository
from app.modules.candidates.schemas import CandidateCreate, CandidateUpdate
from app.modules.candidates.state_machine import validate_transition
from app.modules.messaging.models import MessageTrigger
from app.modules.messaging.service import MessageService
from app.modules.rules.engine import RulesEngine
from app.modules.users.models import AppUser
from app.modules.vacancies.exceptions import VacancyNotFoundError
from app.modules.vacancies.models import VacancyStatus
from app.modules.vacancies.repository import VacancyRepository
from app.modules.workflows.engine import WorkflowEngine
from app.modules.workflows.repository import WorkflowTemplateRepository

logger = structlog.get_logger(__name__)


class CandidateService:
    def __init__(
        self,
        candidates: CandidateRepository,
        vacancies: VacancyRepository,
        workflow_engine: WorkflowEngine | None = None,
        workflow_templates: WorkflowTemplateRepository | None = None,
        rules_engine: RulesEngine | None = None,
        message_service: MessageService | None = None,
    ) -> None:
        self._candidates = candidates
        self._vacancies = vacancies
        self._workflow_engine = workflow_engine
        self._workflow_templates = workflow_templates
        self._rules_engine = rules_engine
        self._message_service = message_service

    async def register(self, tenant_id: UUID, actor: AppUser, data: CandidateCreate) -> Candidate:
        """Alta del candidato en una vacante `open` + primer registro de historial."""
        vacancy = await self._vacancies.get(tenant_id, data.vacancy_id)
        if vacancy is None:
            raise VacancyNotFoundError()
        if vacancy.status != VacancyStatus.OPEN:
            raise VacancyNotOpenError()

        candidate = Candidate(
            tenant_id=tenant_id, **data.model_dump(exclude={"notify_candidate"})
        )
        try:
            created = await self._candidates.add(candidate)
        except IntegrityError as exc:
            raise DuplicateCandidateError() from exc

        self._candidates.add_history(
            CandidateStateHistory(
                tenant_id=tenant_id,
                candidate_id=created.id,
                from_state=None,
                to_state=CandidateState.NEW,
                changed_by=actor.id,
                trigger=StateTrigger.MANUAL,
                comment="Registro del candidato",
            )
        )
        logger.info(
            "candidate_registered",
            candidate_id=str(created.id),
            vacancy_id=str(data.vacancy_id),
            tenant_id=str(tenant_id),
        )

        # Vacante con plantilla de workflow: crear la instancia con snapshot
        # inmutable y arrancar la cadena de pasos (Fase 4).
        if (
            vacancy.workflow_template_id is not None
            and self._workflow_engine is not None
            and self._workflow_templates is not None
        ):
            template = await self._workflow_templates.get(
                tenant_id, vacancy.workflow_template_id
            )
            if template is not None:
                await self._workflow_engine.start(tenant_id, created, template, actor.id)

        if data.notify_candidate and self._message_service is not None:
            try:
                await self._message_service.queue_system_notification(
                    created,
                    template_code="candidate_registration_ack",
                    default_name="Acuse de postulación",
                    default_subject="Hemos recibido tu postulación",
                    default_body=(
                        "Hola $candidate_name,\n\n"
                        "Gracias por postularte a $vacancy_title. Hemos recibido tu "
                        "solicitud y en breve nos pondremos en contacto contigo para "
                        "los siguientes pasos del proceso (cuestionarios, exámenes "
                        "técnicos o psicométricos según aplique).\n\nSaludos."
                    ),
                    trigger=MessageTrigger.MANUAL,
                )
            except Exception:
                logger.warning(
                    "candidate_registration_notification_failed",
                    candidate_id=str(created.id),
                    exc_info=True,
                )
        return created

    async def get(self, tenant_id: UUID, candidate_id: UUID) -> Candidate:
        candidate = await self._candidates.get(tenant_id, candidate_id)
        if candidate is None:
            raise CandidateNotFoundError()
        return candidate

    async def update(
        self, tenant_id: UUID, candidate_id: UUID, data: CandidateUpdate
    ) -> Candidate:
        candidate = await self.get(tenant_id, candidate_id)
        for field, value in data.model_dump(exclude_unset=True).items():
            setattr(candidate, field, value)
        try:
            await self._candidates.flush()
        except IntegrityError as exc:
            raise DuplicateCandidateError() from exc
        return candidate

    async def list(
        self,
        tenant_id: UUID,
        params: PageParams,
        *,
        vacancy_id: UUID | None = None,
        state: CandidateState | None = None,
    ) -> tuple[list[Candidate], int]:
        return await self._candidates.list(
            tenant_id,
            vacancy_id=vacancy_id,
            state=state,
            limit=params.size,
            offset=params.offset,
        )

    async def transition(
        self,
        tenant_id: UUID,
        candidate_id: UUID,
        *,
        to_state: CandidateState,
        comment: str | None,
        actor: AppUser,
        trigger: StateTrigger = StateTrigger.MANUAL,
    ) -> Candidate:
        """Cambia el estado validando la máquina de estados y deja rastro
        en el historial. La decisión siempre es humana en esta fase
        (trigger manual); workflow y reglas la reutilizarán en la Fase 4."""
        candidate = await self.get(tenant_id, candidate_id)
        validate_transition(candidate.state, to_state)

        from_state = candidate.state
        candidate.state = to_state
        candidate.state_updated_at = datetime.now(UTC)

        self._candidates.add_history(
            CandidateStateHistory(
                tenant_id=tenant_id,
                candidate_id=candidate.id,
                from_state=from_state,
                to_state=to_state,
                changed_by=actor.id,
                trigger=trigger,
                comment=comment,
            )
        )
        logger.info(
            "candidate_state_changed",
            candidate_id=str(candidate_id),
            from_state=from_state.value,
            to_state=to_state.value,
            changed_by=str(actor.id),
        )

        # Las transiciones manuales disparan las reglas `state_changed`; las
        # provocadas por reglas llevan trigger `rule` y no re-disparan (sin
        # cascadas).
        if trigger == StateTrigger.MANUAL and self._rules_engine is not None:
            await self._rules_engine.on_state_changed(candidate)
        return candidate

    async def history(
        self, tenant_id: UUID, candidate_id: UUID
    ) -> builtins.list[CandidateStateHistory]:
        await self.get(tenant_id, candidate_id)
        return await self._candidates.list_history(tenant_id, candidate_id)

    async def add_note(
        self, tenant_id: UUID, candidate_id: UUID, *, author: AppUser, body: str
    ) -> CandidateNote:
        candidate = await self.get(tenant_id, candidate_id)
        return await self._candidates.add_note(
            CandidateNote(
                tenant_id=tenant_id,
                candidate_id=candidate.id,
                author_id=author.id,
                body=body,
            )
        )

    async def list_notes(
        self, tenant_id: UUID, candidate_id: UUID
    ) -> builtins.list[CandidateNote]:
        await self.get(tenant_id, candidate_id)
        return await self._candidates.list_notes(tenant_id, candidate_id)
