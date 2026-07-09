from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from app.core.exceptions import ForbiddenError
from app.core.pagination import Page, PageParams
from app.core.security.dependencies import CurrentTenantId, require_role
from app.core.security.keycloak import Role
from app.db.session import TenantScopedSession
from app.modules.interviews.repository import InterviewRepository
from app.modules.users.dependencies import CurrentAppUser
from app.modules.users.repository import UserRepository
from app.modules.vacancies.repository import VacancyRepository
from app.modules.vacancies.schemas import (
    VacancyCreate,
    VacancyFilterParams,
    VacancyRead,
    VacancyUpdate,
)
from app.modules.vacancies.service import VacancyService
from app.modules.workflows.repository import WorkflowTemplateRepository

router = APIRouter(
    prefix="/api/v1/vacancies",
    tags=["vacancies"],
    dependencies=[Depends(require_role(Role.TENANT_ADMIN, Role.RH))],
)

# Detalle: también accesible a interviewer, pero solo de la vacante ligada
# a una entrevista suya (ver `_ensure_can_see_vacancy`) — sin esto,
# `MyInterviewsPage` no puede mostrar el título de la vacante (403).
interviewer_scoped_router = APIRouter(
    prefix="/api/v1/vacancies",
    tags=["vacancies"],
    dependencies=[Depends(require_role(Role.TENANT_ADMIN, Role.RH, Role.INTERVIEWER))],
)

PageQuery = Annotated[PageParams, Query()]

_tenant_admin_guard = Depends(require_role(Role.TENANT_ADMIN))


def _service(session: TenantScopedSession) -> VacancyService:
    return VacancyService(
        VacancyRepository(session),
        UserRepository(session),
        WorkflowTemplateRepository(session),
    )


ServiceDep = Annotated[VacancyService, Depends(_service)]


@router.post("", response_model=VacancyRead, status_code=201)
async def create_vacancy(
    service: ServiceDep,
    tenant_id: CurrentTenantId,
    actor: CurrentAppUser,
    data: VacancyCreate,
) -> VacancyRead:
    """tenant_admin siempre; rh requiere el permiso `can_create_vacancies`."""
    return VacancyRead.model_validate(await service.create(tenant_id, actor, data))


@router.get("", response_model=Page[VacancyRead])
async def list_vacancies(
    service: ServiceDep,
    tenant_id: CurrentTenantId,
    params: Annotated[VacancyFilterParams, Query()],
) -> Page[VacancyRead]:
    items, total = await service.list(
        tenant_id,
        params,
        status=params.status,
        assigned_recruiter_id=params.assigned_recruiter_id,
    )
    return Page(
        items=[VacancyRead.model_validate(v) for v in items],
        total=total,
        page=params.page,
        size=params.size,
    )


async def _ensure_can_see_vacancy(
    session: TenantScopedSession, tenant_id: UUID, actor: CurrentAppUser, vacancy_id: UUID
) -> None:
    """RH/tenant_admin ven cualquier vacante; interviewer solo la de una
    entrevista suya (no gestiona vacantes)."""
    if actor.role != Role.INTERVIEWER:
        return
    has_interview = await InterviewRepository(session).exists_for_vacancy_and_interviewer(
        tenant_id, vacancy_id, actor.id
    )
    if not has_interview:
        raise ForbiddenError("Cannot access this vacancy")


@interviewer_scoped_router.get("/{vacancy_id}", response_model=VacancyRead)
async def get_vacancy(
    service: ServiceDep,
    session: TenantScopedSession,
    tenant_id: CurrentTenantId,
    actor: CurrentAppUser,
    vacancy_id: UUID,
) -> VacancyRead:
    await _ensure_can_see_vacancy(session, tenant_id, actor, vacancy_id)
    return VacancyRead.model_validate(await service.get(tenant_id, vacancy_id))


@router.patch("/{vacancy_id}", response_model=VacancyRead, dependencies=[_tenant_admin_guard])
async def update_vacancy(
    service: ServiceDep, tenant_id: CurrentTenantId, vacancy_id: UUID, data: VacancyUpdate
) -> VacancyRead:
    """Edición, cambio de status (open/paused/closed) y asignación de
    reclutador: solo tenant_admin."""
    return VacancyRead.model_validate(await service.update(tenant_id, vacancy_id, data))
