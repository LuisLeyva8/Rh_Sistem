from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from app.core.pagination import Page, PageParams
from app.core.security.dependencies import CurrentTenantId, require_role
from app.core.security.keycloak import Role
from app.db.session import TenantScopedSession
from app.modules.candidates.repository import CandidateRepository
from app.modules.candidates.schemas import (
    CandidateCreate,
    CandidateFilterParams,
    CandidateRead,
    CandidateUpdate,
    NoteCreate,
    NoteRead,
    StateHistoryRead,
    TransitionRequest,
)
from app.modules.candidates.service import CandidateService
from app.modules.messaging.service import MessageService
from app.modules.rules.engine import RulesEngine
from app.modules.users.dependencies import CurrentAppUser
from app.modules.vacancies.repository import VacancyRepository
from app.modules.workflows.engine import WorkflowEngine
from app.modules.workflows.repository import WorkflowTemplateRepository

router = APIRouter(
    prefix="/api/v1/candidates",
    tags=["candidates"],
    dependencies=[Depends(require_role(Role.TENANT_ADMIN, Role.RH))],
)

PageQuery = Annotated[PageParams, Query()]


def _service(session: TenantScopedSession) -> CandidateService:
    workflow_engine = WorkflowEngine(session)
    return CandidateService(
        CandidateRepository(session),
        VacancyRepository(session),
        workflow_engine=workflow_engine,
        workflow_templates=WorkflowTemplateRepository(session),
        rules_engine=RulesEngine(session, workflow_engine),
        message_service=MessageService(session),
    )


ServiceDep = Annotated[CandidateService, Depends(_service)]


@router.post("", response_model=CandidateRead, status_code=201)
async def register_candidate(
    service: ServiceDep,
    tenant_id: CurrentTenantId,
    actor: CurrentAppUser,
    data: CandidateCreate,
) -> CandidateRead:
    return CandidateRead.model_validate(await service.register(tenant_id, actor, data))


@router.get("", response_model=Page[CandidateRead])
async def list_candidates(
    service: ServiceDep,
    tenant_id: CurrentTenantId,
    params: Annotated[CandidateFilterParams, Query()],
) -> Page[CandidateRead]:
    items, total = await service.list(
        tenant_id, params, vacancy_id=params.vacancy_id, state=params.state
    )
    return Page(
        items=[CandidateRead.model_validate(c) for c in items],
        total=total,
        page=params.page,
        size=params.size,
    )


@router.get("/{candidate_id}", response_model=CandidateRead)
async def get_candidate(
    service: ServiceDep, tenant_id: CurrentTenantId, candidate_id: UUID
) -> CandidateRead:
    return CandidateRead.model_validate(await service.get(tenant_id, candidate_id))


@router.patch("/{candidate_id}", response_model=CandidateRead)
async def update_candidate(
    service: ServiceDep, tenant_id: CurrentTenantId, candidate_id: UUID, data: CandidateUpdate
) -> CandidateRead:
    return CandidateRead.model_validate(await service.update(tenant_id, candidate_id, data))


@router.post("/{candidate_id}/transition", response_model=CandidateRead)
async def transition_candidate(
    service: ServiceDep,
    tenant_id: CurrentTenantId,
    actor: CurrentAppUser,
    candidate_id: UUID,
    data: TransitionRequest,
) -> CandidateRead:
    """Avanza el candidato en el embudo (o lo descarta). Decisión humana:
    queda registrada con autor y comentario en el historial."""
    candidate = await service.transition(
        tenant_id, candidate_id, to_state=data.to_state, comment=data.comment, actor=actor
    )
    return CandidateRead.model_validate(candidate)


@router.get("/{candidate_id}/history", response_model=list[StateHistoryRead])
async def candidate_history(
    service: ServiceDep, tenant_id: CurrentTenantId, candidate_id: UUID
) -> list[StateHistoryRead]:
    entries = await service.history(tenant_id, candidate_id)
    return [StateHistoryRead.model_validate(e) for e in entries]


@router.post("/{candidate_id}/notes", response_model=NoteRead, status_code=201)
async def add_note(
    service: ServiceDep,
    tenant_id: CurrentTenantId,
    actor: CurrentAppUser,
    candidate_id: UUID,
    data: NoteCreate,
) -> NoteRead:
    note = await service.add_note(tenant_id, candidate_id, author=actor, body=data.body)
    return NoteRead.model_validate(note)


@router.get("/{candidate_id}/notes", response_model=list[NoteRead])
async def list_notes(
    service: ServiceDep, tenant_id: CurrentTenantId, candidate_id: UUID
) -> list[NoteRead]:
    notes = await service.list_notes(tenant_id, candidate_id)
    return [NoteRead.model_validate(n) for n in notes]
