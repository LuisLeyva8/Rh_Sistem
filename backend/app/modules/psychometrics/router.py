from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from app.core.pagination import Page, PageParams
from app.core.security.dependencies import CurrentTenantId, require_role
from app.core.security.keycloak import Role
from app.db.session import PlatformSession, TenantScopedSession
from app.modules.candidate_portal.tokens import TokenRepository
from app.modules.candidates.repository import CandidateRepository
from app.modules.messaging.service import MessageService
from app.modules.psychometrics.repository import (
    PsychometricResultRepository,
    PsychometricTestRepository,
)
from app.modules.psychometrics.schemas import (
    AssignmentRead,
    AssignRequest,
    ResultRead,
    TestCreate,
    TestDetailRead,
    TestFilterParams,
    TestRead,
    TestUpdate,
)
from app.modules.psychometrics.service import AssignmentService, TestService
from app.modules.users.dependencies import CurrentAppUser

PageQuery = Annotated[PageParams, Query()]

# ---------------------------------------------------------------------- #
# Plataforma: biblioteca global (super_admin)
# ---------------------------------------------------------------------- #

admin_router = APIRouter(
    prefix="/api/v1/admin/psychometric-tests",
    tags=["psychometrics"],
    dependencies=[Depends(require_role(Role.SUPER_ADMIN))],
)


def _admin_service(session: PlatformSession) -> TestService:
    return TestService(PsychometricTestRepository(session))


AdminServiceDep = Annotated[TestService, Depends(_admin_service)]


@admin_router.post("", response_model=TestDetailRead, status_code=201)
async def create_global_test(service: AdminServiceDep, data: TestCreate) -> TestDetailRead:
    return TestDetailRead.model_validate(await service.create_global(data))


@admin_router.get("", response_model=Page[TestRead])
async def list_global_tests(service: AdminServiceDep, params: PageQuery) -> Page[TestRead]:
    items, total = await service.list_global(params)
    return Page(
        items=[TestRead.model_validate(t) for t in items],
        total=total,
        page=params.page,
        size=params.size,
    )


@admin_router.get("/{test_id}", response_model=TestDetailRead)
async def get_global_test(service: AdminServiceDep, test_id: UUID) -> TestDetailRead:
    return TestDetailRead.model_validate(await service.get_global(test_id))


@admin_router.patch("/{test_id}", response_model=TestDetailRead)
async def update_global_test(
    service: AdminServiceDep, test_id: UUID, data: TestUpdate
) -> TestDetailRead:
    return TestDetailRead.model_validate(await service.update_global(test_id, data))


# ---------------------------------------------------------------------- #
# Tenant: biblioteca visible (globales + propias) y pruebas propias
# ---------------------------------------------------------------------- #

router = APIRouter(
    prefix="/api/v1/psychometric-tests",
    tags=["psychometrics"],
    dependencies=[Depends(require_role(Role.TENANT_ADMIN, Role.RH))],
)

admin_only = Depends(require_role(Role.TENANT_ADMIN))


def _service(session: TenantScopedSession) -> TestService:
    return TestService(PsychometricTestRepository(session))


ServiceDep = Annotated[TestService, Depends(_service)]


@router.post("", response_model=TestDetailRead, status_code=201, dependencies=[admin_only])
async def create_test(
    service: ServiceDep, tenant_id: CurrentTenantId, actor: CurrentAppUser, data: TestCreate
) -> TestDetailRead:
    return TestDetailRead.model_validate(await service.create(tenant_id, actor, data))


@router.get("", response_model=Page[TestRead])
async def list_tests(
    service: ServiceDep,
    tenant_id: CurrentTenantId,
    params: Annotated[TestFilterParams, Query()],
) -> Page[TestRead]:
    items, total = await service.list(
        tenant_id, params, is_active=params.is_active, scope=params.scope
    )
    return Page(
        items=[TestRead.model_validate(t) for t in items],
        total=total,
        page=params.page,
        size=params.size,
    )


@router.get("/{test_id}", response_model=TestDetailRead)
async def get_test(
    service: ServiceDep, tenant_id: CurrentTenantId, test_id: UUID
) -> TestDetailRead:
    return TestDetailRead.model_validate(await service.get(tenant_id, test_id))


@router.patch("/{test_id}", response_model=TestDetailRead, dependencies=[admin_only])
async def update_test(
    service: ServiceDep, tenant_id: CurrentTenantId, test_id: UUID, data: TestUpdate
) -> TestDetailRead:
    """Solo pruebas propias del tenant; las globales son de la plataforma."""
    return TestDetailRead.model_validate(await service.update(tenant_id, test_id, data))


# ---------------------------------------------------------------------- #
# Asignación a candidatos (RH y tenant_admin)
# ---------------------------------------------------------------------- #

assignment_router = APIRouter(
    prefix="/api/v1/candidates/{candidate_id}/psychometrics",
    tags=["psychometrics"],
    dependencies=[Depends(require_role(Role.TENANT_ADMIN, Role.RH))],
)


def _assignments(session: TenantScopedSession) -> AssignmentService:
    return AssignmentService(
        PsychometricTestRepository(session),
        PsychometricResultRepository(session),
        CandidateRepository(session),
        TokenRepository(session),
        message_service=MessageService(session),
    )


AssignmentsDep = Annotated[AssignmentService, Depends(_assignments)]


@assignment_router.post("", response_model=AssignmentRead, status_code=201)
async def assign_test(
    service: AssignmentsDep,
    tenant_id: CurrentTenantId,
    actor: CurrentAppUser,
    candidate_id: UUID,
    data: AssignRequest,
) -> AssignmentRead:
    """Asigna la prueba y devuelve el enlace mágico (única vez que el token
    viaja en claro; hasta la Fase 8 el RH lo envía por su cuenta)."""
    return await service.assign(
        tenant_id,
        actor,
        candidate_id,
        test_id=data.test_id,
        expires_in_days=data.expires_in_days,
    )


@assignment_router.get("", response_model=list[ResultRead])
async def list_candidate_results(
    service: AssignmentsDep, tenant_id: CurrentTenantId, candidate_id: UUID
) -> list[ResultRead]:
    results = await service.list_results(tenant_id, candidate_id)
    return [ResultRead.model_validate(r) for r in results]


@assignment_router.post("/{result_id}/cancel", response_model=ResultRead)
async def cancel_assignment(
    service: AssignmentsDep,
    tenant_id: CurrentTenantId,
    candidate_id: UUID,
    result_id: UUID,
) -> ResultRead:
    """Cancela la aplicación pendiente y revoca sus enlaces mágicos."""
    return ResultRead.model_validate(await service.cancel(tenant_id, candidate_id, result_id))
