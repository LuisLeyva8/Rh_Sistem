from uuid import UUID

import structlog

from app.core.pagination import PageParams
from app.core.security.keycloak import Role
from app.modules.users.models import AppUser, UserStatus
from app.modules.users.repository import UserRepository
from app.modules.vacancies.exceptions import (
    InvalidRecruiterError,
    InvalidWorkflowTemplateError,
    MissingVacancyPermissionError,
    VacancyNotFoundError,
)
from app.modules.vacancies.models import Vacancy, VacancyStatus
from app.modules.vacancies.repository import VacancyRepository
from app.modules.vacancies.schemas import VacancyCreate, VacancyUpdate
from app.modules.workflows.models import WorkflowTemplateStatus
from app.modules.workflows.repository import WorkflowTemplateRepository

logger = structlog.get_logger(__name__)

CAN_CREATE_VACANCIES = "can_create_vacancies"


class VacancyService:
    def __init__(
        self,
        vacancies: VacancyRepository,
        users: UserRepository,
        workflows: WorkflowTemplateRepository,
    ) -> None:
        self._vacancies = vacancies
        self._users = users
        self._workflows = workflows

    async def _validate_workflow_template(self, tenant_id: UUID, template_id: UUID) -> None:
        template = await self._workflows.get(tenant_id, template_id)
        if template is None or template.status != WorkflowTemplateStatus.PUBLISHED:
            raise InvalidWorkflowTemplateError()

    async def _validate_recruiter(self, tenant_id: UUID, recruiter_id: UUID) -> None:
        recruiter = await self._users.get(tenant_id, recruiter_id)
        if (
            recruiter is None
            or recruiter.status != UserStatus.ACTIVE
            or recruiter.role not in (Role.RH, Role.TENANT_ADMIN)
        ):
            raise InvalidRecruiterError()

    async def create(self, tenant_id: UUID, actor: AppUser, data: VacancyCreate) -> Vacancy:
        """tenant_admin siempre puede crear; rh solo con el permiso fino
        `can_create_vacancies` otorgado por su administrador."""
        if actor.role != Role.TENANT_ADMIN and not (actor.permissions or {}).get(
            CAN_CREATE_VACANCIES
        ):
            raise MissingVacancyPermissionError()

        if data.assigned_recruiter_id is not None:
            await self._validate_recruiter(tenant_id, data.assigned_recruiter_id)
        if data.workflow_template_id is not None:
            await self._validate_workflow_template(tenant_id, data.workflow_template_id)

        vacancy = Vacancy(tenant_id=tenant_id, created_by=actor.id, **data.model_dump())
        created = await self._vacancies.add(vacancy)
        logger.info(
            "vacancy_created",
            vacancy_id=str(created.id),
            tenant_id=str(tenant_id),
            created_by=str(actor.id),
        )
        return created

    async def get(self, tenant_id: UUID, vacancy_id: UUID) -> Vacancy:
        vacancy = await self._vacancies.get(tenant_id, vacancy_id)
        if vacancy is None:
            raise VacancyNotFoundError()
        return vacancy

    async def update(self, tenant_id: UUID, vacancy_id: UUID, data: VacancyUpdate) -> Vacancy:
        vacancy = await self.get(tenant_id, vacancy_id)
        changes = data.model_dump(exclude_unset=True)
        if changes.get("assigned_recruiter_id") is not None:
            await self._validate_recruiter(tenant_id, changes["assigned_recruiter_id"])
        if changes.get("workflow_template_id") is not None:
            await self._validate_workflow_template(tenant_id, changes["workflow_template_id"])
        for field, value in changes.items():
            setattr(vacancy, field, value)
        return vacancy

    async def list(
        self,
        tenant_id: UUID,
        params: PageParams,
        *,
        status: VacancyStatus | None = None,
        assigned_recruiter_id: UUID | None = None,
    ) -> tuple[list[Vacancy], int]:
        return await self._vacancies.list(
            tenant_id,
            status=status,
            assigned_recruiter_id=assigned_recruiter_id,
            limit=params.size,
            offset=params.offset,
        )
