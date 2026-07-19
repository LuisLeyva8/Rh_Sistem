from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from app.core.pagination import Page
from app.core.security.dependencies import CurrentTenantId, require_role
from app.core.security.keycloak import Role
from app.core.storage import StoragePort, get_storage
from app.db.session import TenantScopedSession
from app.modules.ai.queue import JobQueuePort, get_job_queue
from app.modules.candidates.repository import CandidateRepository
from app.modules.candidates.service import CandidateService
from app.modules.documents.repository import DocumentRepository
from app.modules.job_applications.repository import JobApplicationRepository
from app.modules.job_applications.schemas import (
    ApproveResponse,
    CvDownloadUrlRead,
    JobApplicationFilterParams,
    JobApplicationRead,
    RejectRequest,
)
from app.modules.job_applications.service import JobApplicationService
from app.modules.messaging.service import MessageService
from app.modules.rules.engine import RulesEngine
from app.modules.users.dependencies import CurrentAppUser
from app.modules.vacancies.exceptions import VacancyNotFoundError
from app.modules.vacancies.repository import VacancyRepository
from app.modules.workflows.engine import WorkflowEngine
from app.modules.workflows.repository import WorkflowTemplateRepository

router = APIRouter(
    tags=["job-applications"],
    dependencies=[Depends(require_role(Role.TENANT_ADMIN, Role.RH))],
)


def _service(
    session: TenantScopedSession,
    storage: Annotated[StoragePort, Depends(get_storage)],
    queue: Annotated[JobQueuePort, Depends(get_job_queue)],
) -> JobApplicationService:
    workflow_engine = WorkflowEngine(session)
    candidate_service = CandidateService(
        CandidateRepository(session),
        VacancyRepository(session),
        workflow_engine=workflow_engine,
        workflow_templates=WorkflowTemplateRepository(session),
        rules_engine=RulesEngine(session, workflow_engine, queue),
        message_service=MessageService(session),
    )
    return JobApplicationService(
        JobApplicationRepository(session),
        storage,
        candidate_service=candidate_service,
        documents=DocumentRepository(session),
    )


ServiceDep = Annotated[JobApplicationService, Depends(_service)]


@router.get("/api/v1/job-applications", response_model=Page[JobApplicationRead])
async def list_all_applications(
    service: ServiceDep,
    tenant_id: CurrentTenantId,
    params: Annotated[JobApplicationFilterParams, Query()],
) -> Page[JobApplicationRead]:
    """Postulaciones de todas las vacantes del tenant — para fusionarlas con
    la lista de Candidatos (marcadas como pendientes de aprobar)."""
    items, total = await service.list_for_tenant(
        tenant_id,
        status=params.status,
        vacancy_id=params.vacancy_id,
        limit=params.size,
        offset=params.offset,
    )
    return Page(
        items=[JobApplicationRead.model_validate(a) for a in items],
        total=total,
        page=params.page,
        size=params.size,
    )


@router.get(
    "/api/v1/vacancies/{vacancy_id}/applications", response_model=list[JobApplicationRead]
)
async def list_applications(
    service: ServiceDep,
    session: TenantScopedSession,
    tenant_id: CurrentTenantId,
    vacancy_id: UUID,
) -> list[JobApplicationRead]:
    """Postulaciones públicas de una vacante, más recientes primero (incluye
    ya revisadas, para que RH vea el historial de aprobadas/rechazadas)."""
    if await VacancyRepository(session).get(tenant_id, vacancy_id) is None:
        raise VacancyNotFoundError()
    applications = await service.list_for_vacancy(tenant_id, vacancy_id)
    return [JobApplicationRead.model_validate(a) for a in applications]


@router.get("/api/v1/job-applications/{application_id}/download", response_model=CvDownloadUrlRead)
async def get_cv_download_url(
    service: ServiceDep, tenant_id: CurrentTenantId, application_id: UUID
) -> CvDownloadUrlRead:
    return CvDownloadUrlRead(url=await service.download_url(tenant_id, application_id))


@router.post("/api/v1/job-applications/{application_id}/approve", response_model=ApproveResponse)
async def approve_application(
    service: ServiceDep,
    tenant_id: CurrentTenantId,
    actor: CurrentAppUser,
    application_id: UUID,
) -> ApproveResponse:
    """Convierte la postulación en un Candidate real y arranca su workflow
    si la vacante tiene una plantilla asignada (mismo flujo que un alta
    manual de RH)."""
    application = await service.approve(tenant_id, application_id, actor)
    assert application.candidate_id is not None
    return ApproveResponse(candidate_id=application.candidate_id)


@router.post("/api/v1/job-applications/{application_id}/reject", response_model=JobApplicationRead)
async def reject_application(
    service: ServiceDep,
    tenant_id: CurrentTenantId,
    actor: CurrentAppUser,
    application_id: UUID,
    data: RejectRequest,
) -> JobApplicationRead:
    application = await service.reject(tenant_id, application_id, actor, data.reason)
    return JobApplicationRead.model_validate(application)
