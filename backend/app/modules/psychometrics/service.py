from __future__ import annotations

import builtins
from uuid import UUID

import structlog

from app.core.pagination import PageParams
from app.modules.candidate_portal.models import TokenPurpose
from app.modules.candidate_portal.tokens import TokenRepository, build_magic_link
from app.modules.candidates.exceptions import CandidateNotFoundError
from app.modules.candidates.models import CandidateState, StateTrigger
from app.modules.candidates.repository import CandidateRepository
from app.modules.candidates.transitions import apply_forward_transition
from app.modules.messaging.models import MessageTrigger
from app.modules.messaging.service import MessageService
from app.modules.psychometrics.exceptions import (
    GlobalTestReadOnlyError,
    PendingResultExistsError,
    PsychometricTestNotFoundError,
    ResultNotFoundError,
    ResultNotPendingError,
)
from app.modules.psychometrics.models import PsychometricResult, PsychometricTest, ResultStatus
from app.modules.psychometrics.repository import (
    PsychometricResultRepository,
    PsychometricTestRepository,
)
from app.modules.psychometrics.schemas import AssignmentRead, TestCreate, TestUpdate
from app.modules.psychometrics.scoring import validate_questions
from app.modules.users.models import AppUser

logger = structlog.get_logger(__name__)


class TestService:
    """Biblioteca de pruebas: globales (super_admin, tenant_id NULL) y
    personalizadas por tenant."""

    def __init__(self, tests: PsychometricTestRepository) -> None:
        self._tests = tests

    # -- Plataforma (pruebas globales) --------------------------------- #

    async def create_global(self, data: TestCreate) -> PsychometricTest:
        test = PsychometricTest(
            tenant_id=None,
            created_by=None,
            **{**data.model_dump(), "questions": validate_questions(data.questions)},
        )
        created = await self._tests.add(test)
        logger.info("psychometric_test_created", test_id=str(created.id), scope="global")
        return created

    async def get_global(self, test_id: UUID) -> PsychometricTest:
        test = await self._tests.get_global(test_id)
        if test is None:
            raise PsychometricTestNotFoundError()
        return test

    async def list_global(
        self, params: PageParams, *, is_active: bool | None = None
    ) -> tuple[list[PsychometricTest], int]:
        return await self._tests.list_global(
            is_active=is_active, limit=params.size, offset=params.offset
        )

    async def update_global(self, test_id: UUID, data: TestUpdate) -> PsychometricTest:
        test = await self.get_global(test_id)
        self._apply_update(test, data)
        await self._tests.flush()
        return test

    # -- Tenant --------------------------------------------------------- #

    async def create(self, tenant_id: UUID, actor: AppUser, data: TestCreate) -> PsychometricTest:
        test = PsychometricTest(
            tenant_id=tenant_id,
            created_by=actor.id,
            **{**data.model_dump(), "questions": validate_questions(data.questions)},
        )
        created = await self._tests.add(test)
        logger.info(
            "psychometric_test_created", test_id=str(created.id), tenant_id=str(tenant_id)
        )
        return created

    async def get(self, tenant_id: UUID, test_id: UUID) -> PsychometricTest:
        """Prueba global o del tenant (visible para aplicar)."""
        test = await self._tests.get_visible(tenant_id, test_id)
        if test is None:
            raise PsychometricTestNotFoundError()
        return test

    async def list(
        self,
        tenant_id: UUID,
        params: PageParams,
        *,
        is_active: bool | None = None,
        scope: str | None = None,
    ) -> tuple[list[PsychometricTest], int]:
        return await self._tests.list_visible(
            tenant_id,
            is_active=is_active,
            scope=scope,
            limit=params.size,
            offset=params.offset,
        )

    async def update(self, tenant_id: UUID, test_id: UUID, data: TestUpdate) -> PsychometricTest:
        test = await self.get(tenant_id, test_id)
        if test.tenant_id is None:
            raise GlobalTestReadOnlyError()
        self._apply_update(test, data)
        await self._tests.flush()
        return test

    def _apply_update(self, test: PsychometricTest, data: TestUpdate) -> None:
        changes = data.model_dump(exclude_unset=True)
        if changes.get("questions") is not None:
            changes["questions"] = validate_questions(changes["questions"])
        for field, value in changes.items():
            setattr(test, field, value)


class AssignmentService:
    """Asignación de pruebas a candidatos con enlace mágico."""

    def __init__(
        self,
        tests: PsychometricTestRepository,
        results: PsychometricResultRepository,
        candidates: CandidateRepository,
        tokens: TokenRepository,
        message_service: MessageService | None = None,
    ) -> None:
        self._tests = tests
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
        test_id: UUID,
        expires_in_days: int,
    ) -> AssignmentRead:
        """Congela las preguntas en el resultado, genera el enlace mágico y
        mueve al candidato a `psychometric_pending` si venía antes en el
        embudo. El token en claro solo existe en esta respuesta."""
        candidate = await self._candidates.get(tenant_id, candidate_id)
        if candidate is None:
            raise CandidateNotFoundError()
        test = await self._tests.get_visible(tenant_id, test_id)
        if test is None or not test.is_active:
            raise PsychometricTestNotFoundError()
        if await self._results.has_pending(tenant_id, candidate_id, test.id):
            raise PendingResultExistsError()

        result = await self._results.add(
            PsychometricResult(
                tenant_id=tenant_id,
                candidate_id=candidate_id,
                test_id=test.id,
                assigned_by=actor.id,
                test_name=test.name,
                instructions=test.instructions,
                time_limit_minutes=test.time_limit_minutes,
                questions_snapshot=test.questions,
            )
        )
        token, raw_token = await self._tokens.create(
            tenant_id=tenant_id,
            candidate_id=candidate_id,
            purpose=TokenPurpose.PSYCHOMETRIC_TEST,
            resource_id=result.id,
            expires_in_days=expires_in_days,
            created_by=actor.id,
        )
        apply_forward_transition(
            self._candidates,
            candidate,
            CandidateState.PSYCHOMETRIC_PENDING,
            trigger=StateTrigger.MANUAL,
            changed_by=actor.id,
            comment=f"Psicométrico '{test.name}' asignado",
        )
        logger.info(
            "psychometric_assigned",
            result_id=str(result.id),
            candidate_id=str(candidate_id),
            test_id=str(test.id),
        )
        if self._message_service is not None:
            try:
                await self._message_service.queue_system_notification(
                    candidate,
                    template_code="psychometric_test_assigned",
                    default_name="Prueba psicométrica asignada",
                    default_subject="Tienes una prueba psicométrica pendiente",
                    default_body=(
                        "Hola $candidate_name,\n\n"
                        "Te hemos asignado la prueba psicométrica '$test_name' "
                        "para el proceso de $vacancy_title. Contéstala en el "
                        "siguiente enlace antes de $expires_at:\n\n$magic_link\n\n"
                        "Saludos."
                    ),
                    trigger=MessageTrigger.MANUAL,
                    variables={
                        "magic_link": build_magic_link(raw_token),
                        "test_name": test.name,
                        "expires_at": token.expires_at.isoformat(),
                    },
                )
            except Exception:
                logger.warning(
                    "psychometric_assignment_notification_failed",
                    candidate_id=str(candidate_id),
                    result_id=str(result.id),
                    exc_info=True,
                )
        return AssignmentRead(
            result_id=result.id,
            test_id=test.id,
            test_name=test.name,
            magic_link=build_magic_link(raw_token),
            token_expires_at=token.expires_at,
        )

    async def list_results(
        self, tenant_id: UUID, candidate_id: UUID
    ) -> builtins.list[PsychometricResult]:
        if await self._candidates.get(tenant_id, candidate_id) is None:
            raise CandidateNotFoundError()
        return await self._results.list_by_candidate(tenant_id, candidate_id)

    async def cancel(
        self, tenant_id: UUID, candidate_id: UUID, result_id: UUID
    ) -> PsychometricResult:
        """Cancela una aplicación pendiente y revoca sus enlaces."""
        result = await self._results.get(tenant_id, result_id)
        if result is None or result.candidate_id != candidate_id:
            raise ResultNotFoundError()
        if result.status != ResultStatus.PENDING:
            raise ResultNotPendingError(result.status.value)
        result.status = ResultStatus.CANCELLED
        revoked = await self._tokens.revoke_for_resource(tenant_id, result.id)
        logger.info(
            "psychometric_cancelled", result_id=str(result_id), tokens_revoked=revoked
        )
        return result
