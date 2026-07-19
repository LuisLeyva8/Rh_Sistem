from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from app.core.exceptions import ForbiddenError
from app.core.pagination import Page, PageParams
from app.core.security.dependencies import CurrentTenantId, require_role
from app.core.security.keycloak import Role
from app.db.session import TenantScopedSession
from app.modules.ai.queue import JobQueuePort, get_job_queue
from app.modules.candidates.repository import CandidateRepository
from app.modules.candidates.schemas import (
    CandidateCreate,
    CandidateFilterParams,
    CandidateInterviewEvaluationRead,
    CandidateRead,
    CandidateUpdate,
    NoteCreate,
    NoteRead,
    StateHistoryRead,
    TransitionRequest,
)
from app.modules.candidates.service import CandidateService
from app.modules.interviews.repository import EvaluationRepository, InterviewRepository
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

# Detalle + notas: también accesibles a interviewer, pero solo del candidato
# que entrevistó (ver `_ensure_can_see_candidate`) — por eso viven en un
# router aparte con su propio guard, en vez de heredar el de `router`
# (TENANT_ADMIN/RH). Sin esto, `MyInterviewsPage` no puede mostrar el nombre
# del candidato/vacante de la propia agenda del interviewer (403).
interviewer_scoped_router = APIRouter(
    prefix="/api/v1/candidates",
    tags=["candidates"],
    dependencies=[Depends(require_role(Role.TENANT_ADMIN, Role.RH, Role.INTERVIEWER))],
)

PageQuery = Annotated[PageParams, Query()]


def _service(
    session: TenantScopedSession, queue: Annotated[JobQueuePort, Depends(get_job_queue)]
) -> CandidateService:
    workflow_engine = WorkflowEngine(session)
    return CandidateService(
        CandidateRepository(session),
        VacancyRepository(session),
        workflow_engine=workflow_engine,
        workflow_templates=WorkflowTemplateRepository(session),
        rules_engine=RulesEngine(session, workflow_engine, queue),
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


async def _ensure_can_see_candidate(
    session: TenantScopedSession, tenant_id: UUID, actor: CurrentAppUser, candidate_id: UUID
) -> None:
    """RH/tenant_admin ven cualquier candidato; interviewer solo a quien
    entrevistó (no tiene acceso al resto del expediente)."""
    if actor.role != Role.INTERVIEWER:
        return
    has_interview = await InterviewRepository(session).exists_for_candidate_and_interviewer(
        tenant_id, candidate_id, actor.id
    )
    if not has_interview:
        raise ForbiddenError("Cannot access this candidate")


@interviewer_scoped_router.get("/{candidate_id}", response_model=CandidateRead)
async def get_candidate(
    service: ServiceDep,
    session: TenantScopedSession,
    tenant_id: CurrentTenantId,
    actor: CurrentAppUser,
    candidate_id: UUID,
) -> CandidateRead:
    await _ensure_can_see_candidate(session, tenant_id, actor, candidate_id)
    return CandidateRead.model_validate(await service.get(tenant_id, candidate_id))


@interviewer_scoped_router.post("/{candidate_id}/notes", response_model=NoteRead, status_code=201)
async def add_note(
    service: ServiceDep,
    session: TenantScopedSession,
    tenant_id: CurrentTenantId,
    actor: CurrentAppUser,
    candidate_id: UUID,
    data: NoteCreate,
) -> NoteRead:
    await _ensure_can_see_candidate(session, tenant_id, actor, candidate_id)
    note = await service.add_note(tenant_id, candidate_id, author=actor, body=data.body)
    return NoteRead.model_validate(note)


@interviewer_scoped_router.get("/{candidate_id}/notes", response_model=list[NoteRead])
async def list_notes(
    service: ServiceDep,
    session: TenantScopedSession,
    tenant_id: CurrentTenantId,
    actor: CurrentAppUser,
    candidate_id: UUID,
) -> list[NoteRead]:
    await _ensure_can_see_candidate(session, tenant_id, actor, candidate_id)
    notes = await service.list_notes(tenant_id, candidate_id)
    return [NoteRead.model_validate(n) for n in notes]


@interviewer_scoped_router.get(
    "/{candidate_id}/interview-evaluations", response_model=list[CandidateInterviewEvaluationRead]
)
async def list_interview_evaluations(
    service: ServiceDep,
    session: TenantScopedSession,
    tenant_id: CurrentTenantId,
    actor: CurrentAppUser,
    candidate_id: UUID,
) -> list[CandidateInterviewEvaluationRead]:
    """Evaluaciones de entrevista del candidato con su contexto (tipo y
    fecha), para mostrarlas de forma estructurada en el expediente."""
    await _ensure_can_see_candidate(session, tenant_id, actor, candidate_id)
    await service.get(tenant_id, candidate_id)
    interviews = await InterviewRepository(session).list_by_candidate(tenant_id, candidate_id)
    evaluation_repo = EvaluationRepository(session)
    rows: list[CandidateInterviewEvaluationRead] = []
    for interview in interviews:
        for evaluation in await evaluation_repo.list_by_interview(tenant_id, interview.id):
            rows.append(
                CandidateInterviewEvaluationRead(
                    id=evaluation.id,
                    interview_id=interview.id,
                    interview_kind=interview.kind,
                    interview_scheduled_at=interview.scheduled_at,
                    evaluator_id=evaluation.evaluator_id,
                    scores=evaluation.scores,
                    overall_score=evaluation.overall_score,
                    recommendation=evaluation.recommendation,
                    strengths=evaluation.strengths,
                    weaknesses=evaluation.weaknesses,
                    comments=evaluation.comments,
                    created_at=evaluation.created_at,
                )
            )
    rows.sort(key=lambda r: r.created_at, reverse=True)
    return rows
