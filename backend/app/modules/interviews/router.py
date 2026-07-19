from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends

from app.core.security.dependencies import CurrentTenantId, require_role
from app.core.security.keycloak import Role
from app.db.session import TenantScopedSession
from app.modules.ai.queue import JobQueuePort, get_job_queue
from app.modules.interviews.schemas import (
    EvaluationCreate,
    EvaluationRead,
    InterviewCreate,
    InterviewRead,
    InterviewUpdate,
)
from app.modules.interviews.service import InterviewService
from app.modules.users.dependencies import CurrentAppUser

# ---------------------------------------------------------------------- #
# Agenda y ciclo de vida (tenant_admin y RH)
# ---------------------------------------------------------------------- #

router = APIRouter(
    prefix="/api/v1",
    tags=["interviews"],
    dependencies=[Depends(require_role(Role.TENANT_ADMIN, Role.RH))],
)


def _service(
    session: TenantScopedSession, queue: Annotated[JobQueuePort, Depends(get_job_queue)]
) -> InterviewService:
    return InterviewService(session, queue)


ServiceDep = Annotated[InterviewService, Depends(_service)]


@router.post(
    "/candidates/{candidate_id}/interviews", response_model=InterviewRead, status_code=201
)
async def schedule_interview(
    service: ServiceDep,
    tenant_id: CurrentTenantId,
    actor: CurrentAppUser,
    candidate_id: UUID,
    data: InterviewCreate,
) -> InterviewRead:
    """Agenda la entrevista y mueve al candidato a la etapa correspondiente
    (hr_interview/technical_interview) si venía antes en el embudo."""
    return InterviewRead.model_validate(
        await service.schedule(tenant_id, actor, candidate_id, data)
    )


@router.get("/candidates/{candidate_id}/interviews", response_model=list[InterviewRead])
async def list_candidate_interviews(
    service: ServiceDep, tenant_id: CurrentTenantId, candidate_id: UUID
) -> list[InterviewRead]:
    interviews = await service.list_by_candidate(tenant_id, candidate_id)
    return [InterviewRead.model_validate(i) for i in interviews]


@router.patch("/interviews/{interview_id}", response_model=InterviewRead)
async def update_interview(
    service: ServiceDep, tenant_id: CurrentTenantId, interview_id: UUID, data: InterviewUpdate
) -> InterviewRead:
    return InterviewRead.model_validate(await service.update(tenant_id, interview_id, data))


# ---------------------------------------------------------------------- #
# Vista del entrevistador + evaluación (incluye rol interviewer)
# ---------------------------------------------------------------------- #

interviewer_router = APIRouter(
    prefix="/api/v1/interviews",
    tags=["interviews"],
    dependencies=[Depends(require_role(Role.TENANT_ADMIN, Role.RH, Role.INTERVIEWER))],
)


@interviewer_router.post("/{interview_id}/cancel", response_model=InterviewRead)
async def cancel_interview(
    service: ServiceDep, tenant_id: CurrentTenantId, actor: CurrentAppUser, interview_id: UUID
) -> InterviewRead:
    """Staff cancela cualquiera; un interviewer solo las suyas (ver `get_visible`)."""
    return InterviewRead.model_validate(await service.cancel(tenant_id, actor, interview_id))


@interviewer_router.post("/{interview_id}/no-show", response_model=InterviewRead)
async def mark_interview_no_show(
    service: ServiceDep, tenant_id: CurrentTenantId, actor: CurrentAppUser, interview_id: UUID
) -> InterviewRead:
    """Staff marca cualquiera; un interviewer solo las suyas (ver `get_visible`)."""
    return InterviewRead.model_validate(await service.mark_no_show(tenant_id, actor, interview_id))


@interviewer_router.get("/mine", response_model=list[InterviewRead])
async def list_my_interviews(
    service: ServiceDep, tenant_id: CurrentTenantId, actor: CurrentAppUser
) -> list[InterviewRead]:
    """Entrevistas asignadas al usuario autenticado (agenda del interviewer)."""
    interviews = await service.list_mine(tenant_id, actor)
    return [InterviewRead.model_validate(i) for i in interviews]


@interviewer_router.get("/{interview_id}", response_model=InterviewRead)
async def get_interview(
    service: ServiceDep,
    tenant_id: CurrentTenantId,
    actor: CurrentAppUser,
    interview_id: UUID,
) -> InterviewRead:
    """Staff ve cualquiera; un interviewer solo las suyas."""
    return InterviewRead.model_validate(
        await service.get_visible(tenant_id, actor, interview_id)
    )


@interviewer_router.post(
    "/{interview_id}/evaluation", response_model=EvaluationRead, status_code=201
)
async def submit_evaluation(
    service: ServiceDep,
    tenant_id: CurrentTenantId,
    actor: CurrentAppUser,
    interview_id: UUID,
    data: EvaluationCreate,
) -> EvaluationRead:
    """Captura estructurada (criterios 1-5 + recomendación). Marca la
    entrevista como completada y completa el paso `interview` del workflow
    si el tipo coincide."""
    return EvaluationRead.model_validate(
        await service.evaluate(tenant_id, actor, interview_id, data)
    )


@interviewer_router.get("/{interview_id}/evaluation/mine", response_model=EvaluationRead | None)
async def get_my_evaluation(
    service: ServiceDep,
    tenant_id: CurrentTenantId,
    actor: CurrentAppUser,
    interview_id: UUID,
) -> EvaluationRead | None:
    """Propia evaluación (si existe) para precargar el modal en modo edición."""
    evaluation = await service.get_my_evaluation(tenant_id, actor, interview_id)
    return EvaluationRead.model_validate(evaluation) if evaluation is not None else None


@interviewer_router.patch("/{interview_id}/evaluation", response_model=EvaluationRead)
async def update_evaluation(
    service: ServiceDep,
    tenant_id: CurrentTenantId,
    actor: CurrentAppUser,
    interview_id: UUID,
    data: EvaluationCreate,
) -> EvaluationRead:
    """Corrige la propia evaluación ya enviada."""
    return EvaluationRead.model_validate(
        await service.update_evaluation(tenant_id, actor, interview_id, data)
    )


@interviewer_router.get("/{interview_id}/evaluations", response_model=list[EvaluationRead])
async def list_evaluations(
    service: ServiceDep,
    tenant_id: CurrentTenantId,
    actor: CurrentAppUser,
    interview_id: UUID,
) -> list[EvaluationRead]:
    evaluations = await service.list_evaluations(tenant_id, actor, interview_id)
    return [EvaluationRead.model_validate(e) for e in evaluations]
