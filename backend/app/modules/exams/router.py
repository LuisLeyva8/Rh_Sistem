from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, File, UploadFile

from app.core.security.dependencies import CurrentTenantId, require_role
from app.core.security.keycloak import Role
from app.core.storage import StoragePort, get_proctoring_storage
from app.db.session import TenantScopedSession
from app.modules.ai.queue import JobQueuePort, get_job_queue
from app.modules.candidate_portal.tokens import TokenRepository
from app.modules.candidates.repository import CandidateRepository
from app.modules.exams.repository import ExamResultRepository, TechnicalExamRepository
from app.modules.exams.schemas import (
    AssignExamRequest,
    ExamAssignmentRead,
    ExamCreate,
    ExamDetailRead,
    ExamRead,
    ExamResultRead,
    ManualExamCreate,
    ManualGradeRequest,
    PendingReviewResultRead,
)
from app.modules.exams.service import ExamAssignmentService, ExamReviewService, ExamService
from app.modules.messaging.service import MessageService
from app.modules.users.dependencies import CurrentAppUser
from app.modules.vacancies.repository import VacancyRepository

# ---------------------------------------------------------------------- #
# Biblioteca de exámenes por vacante (tenant_admin y RH)
# ---------------------------------------------------------------------- #

router = APIRouter(
    prefix="/api/v1",
    tags=["technical-exams"],
    dependencies=[Depends(require_role(Role.TENANT_ADMIN, Role.RH))],
)


def _service(
    session: TenantScopedSession, queue: Annotated[JobQueuePort, Depends(get_job_queue)]
) -> ExamService:
    return ExamService(
        TechnicalExamRepository(session),
        VacancyRepository(session),
        queue,
        ExamResultRepository(session),
    )


ServiceDep = Annotated[ExamService, Depends(_service)]


@router.post(
    "/vacancies/{vacancy_id}/technical-exams", response_model=ExamRead, status_code=202
)
async def create_exam(
    service: ServiceDep,
    tenant_id: CurrentTenantId,
    actor: CurrentAppUser,
    vacancy_id: UUID,
    data: ExamCreate,
) -> ExamRead:
    """Crea el examen y encola su generación con IA en el worker: nace en
    `generating` y queda `ready` (o `failed`) al terminar."""
    return ExamRead.model_validate(await service.create(tenant_id, actor, vacancy_id, data))


@router.post(
    "/vacancies/{vacancy_id}/technical-exams/manual",
    response_model=ExamDetailRead,
    status_code=201,
)
async def create_manual_exam(
    service: ServiceDep,
    tenant_id: CurrentTenantId,
    actor: CurrentAppUser,
    vacancy_id: UUID,
    data: ManualExamCreate,
) -> ExamDetailRead:
    """Crea un examen con preguntas escritas por RH/tenant_admin: queda
    `ready` de inmediato, sin pasar por el worker de generación con IA."""
    return ExamDetailRead.model_validate(
        await service.create_manual(tenant_id, actor, vacancy_id, data)
    )


@router.patch("/technical-exams/{exam_id}", response_model=ExamDetailRead)
async def update_manual_exam(
    service: ServiceDep,
    tenant_id: CurrentTenantId,
    exam_id: UUID,
    data: ManualExamCreate,
) -> ExamDetailRead:
    """Reemplaza título/descripción/preguntas del examen (manual o IA). Solo
    mientras esté `ready` y sin candidatos asignados."""
    return ExamDetailRead.model_validate(
        await service.update_manual(tenant_id, exam_id, data)
    )


@router.get("/vacancies/{vacancy_id}/technical-exams", response_model=list[ExamRead])
async def list_vacancy_exams(
    service: ServiceDep,
    tenant_id: CurrentTenantId,
    vacancy_id: UUID,
    include_archived: bool = False,
) -> list[ExamRead]:
    exams = await service.list_by_vacancy(tenant_id, vacancy_id, include_archived=include_archived)
    return [ExamRead.model_validate(e) for e in exams]


@router.get("/technical-exams/{exam_id}", response_model=ExamDetailRead)
async def get_exam(
    service: ServiceDep, tenant_id: CurrentTenantId, exam_id: UUID
) -> ExamDetailRead:
    """Incluye preguntas con respuestas correctas: solo personal del tenant."""
    return ExamDetailRead.model_validate(await service.get(tenant_id, exam_id))


@router.post("/technical-exams/{exam_id}/archive", response_model=ExamRead)
async def archive_exam(
    service: ServiceDep, tenant_id: CurrentTenantId, exam_id: UUID
) -> ExamRead:
    return ExamRead.model_validate(await service.archive(tenant_id, exam_id))


@router.post("/technical-exams/{exam_id}/unarchive", response_model=ExamRead)
async def unarchive_exam(
    service: ServiceDep, tenant_id: CurrentTenantId, exam_id: UUID
) -> ExamRead:
    return ExamRead.model_validate(await service.unarchive(tenant_id, exam_id))


# ---------------------------------------------------------------------- #
# Asignación a candidatos (RH y tenant_admin)
# ---------------------------------------------------------------------- #

assignment_router = APIRouter(
    prefix="/api/v1/candidates/{candidate_id}/technical-exams",
    tags=["technical-exams"],
    dependencies=[Depends(require_role(Role.TENANT_ADMIN, Role.RH))],
)


def _assignments(session: TenantScopedSession) -> ExamAssignmentService:
    return ExamAssignmentService(
        TechnicalExamRepository(session),
        ExamResultRepository(session),
        CandidateRepository(session),
        TokenRepository(session),
        message_service=MessageService(session),
    )


AssignmentsDep = Annotated[ExamAssignmentService, Depends(_assignments)]


@assignment_router.post("", response_model=ExamAssignmentRead, status_code=201)
async def assign_exam(
    service: AssignmentsDep,
    tenant_id: CurrentTenantId,
    actor: CurrentAppUser,
    candidate_id: UUID,
    data: AssignExamRequest,
) -> ExamAssignmentRead:
    """Asigna el examen y devuelve el enlace mágico (única vez que el token
    viaja en claro; hasta la Fase 8 el RH lo envía por su cuenta)."""
    return await service.assign(
        tenant_id,
        actor,
        candidate_id,
        exam_id=data.exam_id,
        expires_in_days=data.expires_in_days,
    )


@assignment_router.get("", response_model=list[ExamResultRead])
async def list_candidate_exam_results(
    service: AssignmentsDep, tenant_id: CurrentTenantId, candidate_id: UUID
) -> list[ExamResultRead]:
    results = await service.list_results(tenant_id, candidate_id)
    return [ExamResultRead.model_validate(r) for r in results]


@assignment_router.post("/{result_id}/scan", response_model=ExamResultRead, status_code=202)
async def upload_exam_scan(
    service: AssignmentsDep,
    tenant_id: CurrentTenantId,
    candidate_id: UUID,
    result_id: UUID,
    queue: Annotated[JobQueuePort, Depends(get_job_queue)],
    storage: Annotated[StoragePort, Depends(get_proctoring_storage)],
    file: Annotated[UploadFile, File()],
) -> ExamResultRead:
    """Examen en papel: sube el escaneo (PDF/PNG/JPEG, máx 10 MB) y encola
    el OCR — extrae respuestas contra el snapshot y dispara la calificación."""
    data = await file.read()
    result = await service.upload_scan(
        tenant_id,
        candidate_id,
        result_id,
        storage=storage,
        queue=queue,
        content_type=file.content_type or "application/octet-stream",
        data=data,
    )
    return ExamResultRead.model_validate(result)


@assignment_router.post("/{result_id}/cancel", response_model=ExamResultRead)
async def cancel_exam_assignment(
    service: AssignmentsDep,
    tenant_id: CurrentTenantId,
    candidate_id: UUID,
    result_id: UUID,
) -> ExamResultRead:
    """Cancela la aplicación pendiente y revoca sus enlaces mágicos."""
    return ExamResultRead.model_validate(
        await service.cancel(tenant_id, candidate_id, result_id)
    )


# ---------------------------------------------------------------------- #
# Revisión manual de resultados en `pending_review` (RH y tenant_admin)
# ---------------------------------------------------------------------- #

review_router = APIRouter(
    prefix="/api/v1/technical-exams/results",
    tags=["technical-exams"],
    dependencies=[Depends(require_role(Role.TENANT_ADMIN, Role.RH))],
)


def _review_service(session: TenantScopedSession) -> ExamReviewService:
    return ExamReviewService(
        session, ExamResultRepository(session), CandidateRepository(session)
    )


ReviewServiceDep = Annotated[ExamReviewService, Depends(_review_service)]


@review_router.get("/pending-review", response_model=list[PendingReviewResultRead])
async def list_pending_review(
    service: ReviewServiceDep, tenant_id: CurrentTenantId
) -> list[PendingReviewResultRead]:
    """Resultados con MC/abiertas-IA ya calificadas, esperando que RH
    califique a mano las abiertas de `grading_mode='human'`."""
    pending = await service.list_pending_review(tenant_id)
    return [
        PendingReviewResultRead.model_validate(
            {**ExamResultRead.model_validate(result).model_dump(), "candidate_name": name}
        )
        for result, name in pending
    ]


@review_router.post("/{result_id}/manual-grade", response_model=ExamResultRead)
async def submit_manual_grade(
    service: ReviewServiceDep,
    tenant_id: CurrentTenantId,
    result_id: UUID,
    data: ManualGradeRequest,
) -> ExamResultRead:
    """Combina las calificaciones manuales con lo ya calificado (MC/IA) y
    cierra el resultado por el mismo camino que la calificación automática."""
    return ExamResultRead.model_validate(
        await service.submit_manual_grades(tenant_id, result_id, data.grades)
    )
