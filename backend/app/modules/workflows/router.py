from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from app.core.pagination import Page, PageParams
from app.core.security.dependencies import CurrentTenantId, require_role
from app.core.security.keycloak import Role
from app.db.session import TenantScopedSession
from app.modules.users.dependencies import CurrentAppUser
from app.modules.workflows.engine import WorkflowEngine
from app.modules.workflows.models import WorkflowInstance, WorkflowInstanceStep
from app.modules.workflows.repository import WorkflowTemplateRepository
from app.modules.workflows.schemas import (
    AdvanceRequest,
    BlockRead,
    BlocksReplaceRequest,
    InstanceDetailRead,
    InstanceRead,
    StepRead,
    TemplateCreate,
    TemplateDetailRead,
    TemplateFilterParams,
    TemplateRead,
    TemplateUpdate,
)
from app.modules.workflows.service import WorkflowTemplateService

router = APIRouter(
    prefix="/api/v1/workflow-templates",
    tags=["workflows"],
    dependencies=[Depends(require_role(Role.TENANT_ADMIN, Role.RH))],
)

# Administrar plantillas es de tenant_admin; RH solo consulta.
admin_only = Depends(require_role(Role.TENANT_ADMIN))

PageQuery = Annotated[PageParams, Query()]


def _service(session: TenantScopedSession) -> WorkflowTemplateService:
    return WorkflowTemplateService(WorkflowTemplateRepository(session))


ServiceDep = Annotated[WorkflowTemplateService, Depends(_service)]


async def _detail(
    service: WorkflowTemplateService, tenant_id: UUID, template_id: UUID
) -> TemplateDetailRead:
    template = await service.get(tenant_id, template_id)
    blocks = await service.get_blocks(tenant_id, template_id)
    base = TemplateRead.model_validate(template)
    return TemplateDetailRead(
        **base.model_dump(), blocks=[BlockRead.model_validate(b) for b in blocks]
    )


@router.post("", response_model=TemplateRead, status_code=201, dependencies=[admin_only])
async def create_template(
    service: ServiceDep, tenant_id: CurrentTenantId, actor: CurrentAppUser, data: TemplateCreate
) -> TemplateRead:
    return TemplateRead.model_validate(await service.create(tenant_id, actor, data))


@router.get("", response_model=Page[TemplateRead])
async def list_templates(
    service: ServiceDep,
    tenant_id: CurrentTenantId,
    params: Annotated[TemplateFilterParams, Query()],
) -> Page[TemplateRead]:
    items, total = await service.list(tenant_id, params, status=params.status)
    return Page(
        items=[TemplateRead.model_validate(t) for t in items],
        total=total,
        page=params.page,
        size=params.size,
    )


@router.get("/{template_id}", response_model=TemplateDetailRead)
async def get_template(
    service: ServiceDep, tenant_id: CurrentTenantId, template_id: UUID
) -> TemplateDetailRead:
    return await _detail(service, tenant_id, template_id)


@router.patch("/{template_id}", response_model=TemplateRead, dependencies=[admin_only])
async def update_template(
    service: ServiceDep, tenant_id: CurrentTenantId, template_id: UUID, data: TemplateUpdate
) -> TemplateRead:
    return TemplateRead.model_validate(await service.update(tenant_id, template_id, data))


@router.put("/{template_id}/blocks", response_model=list[BlockRead], dependencies=[admin_only])
async def replace_blocks(
    service: ServiceDep,
    tenant_id: CurrentTenantId,
    template_id: UUID,
    data: BlocksReplaceRequest,
) -> list[BlockRead]:
    """Reemplaza la lista completa de bloques del borrador; la posición la
    da el orden del arreglo."""
    blocks = await service.replace_blocks(tenant_id, template_id, data.blocks)
    return [BlockRead.model_validate(b) for b in blocks]


@router.post("/{template_id}/publish", response_model=TemplateRead, dependencies=[admin_only])
async def publish_template(
    service: ServiceDep, tenant_id: CurrentTenantId, template_id: UUID
) -> TemplateRead:
    return TemplateRead.model_validate(await service.publish(tenant_id, template_id))


@router.post("/{template_id}/archive", response_model=TemplateRead, dependencies=[admin_only])
async def archive_template(
    service: ServiceDep, tenant_id: CurrentTenantId, template_id: UUID
) -> TemplateRead:
    return TemplateRead.model_validate(await service.archive(tenant_id, template_id))


@router.post(
    "/{template_id}/new-version",
    response_model=TemplateDetailRead,
    status_code=201,
    dependencies=[admin_only],
)
async def new_template_version(
    service: ServiceDep, tenant_id: CurrentTenantId, actor: CurrentAppUser, template_id: UUID
) -> TemplateDetailRead:
    clone = await service.new_version(tenant_id, template_id, actor)
    return await _detail(service, tenant_id, clone.id)


@router.delete("/{template_id}", status_code=204, dependencies=[admin_only])
async def delete_draft_template(
    service: ServiceDep, tenant_id: CurrentTenantId, template_id: UUID
) -> None:
    await service.delete_draft(tenant_id, template_id)


# --------------------------------------------------------------------- #
# Workflow del candidato
# --------------------------------------------------------------------- #

candidate_workflow_router = APIRouter(
    prefix="/api/v1/candidates/{candidate_id}/workflow",
    tags=["workflows"],
    dependencies=[Depends(require_role(Role.TENANT_ADMIN, Role.RH))],
)


def _engine(session: TenantScopedSession) -> WorkflowEngine:
    return WorkflowEngine(session)


EngineDep = Annotated[WorkflowEngine, Depends(_engine)]


def _instance_detail(
    instance: WorkflowInstance, steps: list[WorkflowInstanceStep]
) -> InstanceDetailRead:
    base = InstanceRead.model_validate(instance)
    return InstanceDetailRead(
        **base.model_dump(), steps=[StepRead.model_validate(s) for s in steps]
    )


@candidate_workflow_router.get("", response_model=InstanceDetailRead)
async def get_candidate_workflow(
    engine: EngineDep, tenant_id: CurrentTenantId, candidate_id: UUID
) -> InstanceDetailRead:
    instance, steps = await engine.get_instance(tenant_id, candidate_id)
    return _instance_detail(instance, steps)


@candidate_workflow_router.post("/advance", response_model=InstanceDetailRead)
async def advance_candidate_workflow(
    engine: EngineDep,
    tenant_id: CurrentTenantId,
    actor: CurrentAppUser,
    candidate_id: UUID,
    data: AdvanceRequest,
) -> InstanceDetailRead:
    """Completa el paso manual activo; los pasos automáticos siguientes se
    encadenan hasta el próximo paso manual o el final del flujo."""
    instance, steps = await engine.advance(
        tenant_id, candidate_id, actor_id=actor.id, comment=data.comment
    )
    return _instance_detail(instance, steps)


@candidate_workflow_router.post("/skip", response_model=InstanceDetailRead)
async def skip_candidate_workflow_step(
    engine: EngineDep,
    tenant_id: CurrentTenantId,
    actor: CurrentAppUser,
    candidate_id: UUID,
    data: AdvanceRequest,
) -> InstanceDetailRead:
    """Salta el paso manual activo sin aplicar su efecto en el embudo."""
    instance, steps = await engine.advance(
        tenant_id, candidate_id, actor_id=actor.id, comment=data.comment, skip_step=True
    )
    return _instance_detail(instance, steps)
