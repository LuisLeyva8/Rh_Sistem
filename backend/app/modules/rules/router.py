from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from app.core.pagination import Page
from app.core.security.dependencies import CurrentTenantId, require_role
from app.core.security.keycloak import Role
from app.db.session import TenantScopedSession
from app.modules.rules.repository import RuleRepository
from app.modules.rules.schemas import (
    ExecutionLogRead,
    RuleCreate,
    RuleFilterParams,
    RuleRead,
    RuleUpdate,
)
from app.modules.rules.service import RuleService
from app.modules.users.dependencies import CurrentAppUser
from app.modules.vacancies.repository import VacancyRepository

# Configurar reglas es responsabilidad del administrador del tenant.
router = APIRouter(
    prefix="/api/v1/rules",
    tags=["rules"],
    dependencies=[Depends(require_role(Role.TENANT_ADMIN))],
)


def _service(session: TenantScopedSession) -> RuleService:
    return RuleService(RuleRepository(session), VacancyRepository(session))


ServiceDep = Annotated[RuleService, Depends(_service)]


@router.post("", response_model=RuleRead, status_code=201)
async def create_rule(
    service: ServiceDep, tenant_id: CurrentTenantId, actor: CurrentAppUser, data: RuleCreate
) -> RuleRead:
    return RuleRead.model_validate(await service.create(tenant_id, actor, data))


@router.get("", response_model=Page[RuleRead])
async def list_rules(
    service: ServiceDep,
    tenant_id: CurrentTenantId,
    params: Annotated[RuleFilterParams, Query()],
) -> Page[RuleRead]:
    items, total = await service.list(
        tenant_id, params, event_type=params.event_type, is_active=params.is_active
    )
    return Page(
        items=[RuleRead.model_validate(r) for r in items],
        total=total,
        page=params.page,
        size=params.size,
    )


@router.get("/{rule_id}", response_model=RuleRead)
async def get_rule(service: ServiceDep, tenant_id: CurrentTenantId, rule_id: UUID) -> RuleRead:
    return RuleRead.model_validate(await service.get(tenant_id, rule_id))


@router.patch("/{rule_id}", response_model=RuleRead)
async def update_rule(
    service: ServiceDep, tenant_id: CurrentTenantId, rule_id: UUID, data: RuleUpdate
) -> RuleRead:
    return RuleRead.model_validate(await service.update(tenant_id, rule_id, data))


@router.delete("/{rule_id}", status_code=204)
async def delete_rule(service: ServiceDep, tenant_id: CurrentTenantId, rule_id: UUID) -> None:
    await service.delete(tenant_id, rule_id)


@router.get("/{rule_id}/executions", response_model=list[ExecutionLogRead])
async def rule_executions(
    service: ServiceDep, tenant_id: CurrentTenantId, rule_id: UUID
) -> list[ExecutionLogRead]:
    entries = await service.executions(tenant_id, rule_id)
    return [ExecutionLogRead.model_validate(e) for e in entries]
