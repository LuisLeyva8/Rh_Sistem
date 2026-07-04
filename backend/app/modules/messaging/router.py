from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends

from app.core.security.dependencies import CurrentTenantId, require_role
from app.core.security.keycloak import Role
from app.db.session import TenantScopedSession
from app.modules.messaging.repository import MessageTemplateRepository
from app.modules.messaging.schemas import (
    MessageRead,
    SendMessageRequest,
    TemplateCreate,
    TemplateRead,
    TemplateUpdate,
)
from app.modules.messaging.service import MessageService, TemplateService
from app.modules.users.dependencies import CurrentAppUser

# ---------------------------------------------------------------------- #
# Plantillas (administra tenant_admin; RH consulta)
# ---------------------------------------------------------------------- #

templates_router = APIRouter(
    prefix="/api/v1/message-templates",
    tags=["messaging"],
    dependencies=[Depends(require_role(Role.TENANT_ADMIN, Role.RH))],
)

admin_only = Depends(require_role(Role.TENANT_ADMIN))


def _templates(session: TenantScopedSession) -> TemplateService:
    return TemplateService(MessageTemplateRepository(session))


TemplatesDep = Annotated[TemplateService, Depends(_templates)]


@templates_router.post("", response_model=TemplateRead, status_code=201, dependencies=[admin_only])
async def create_template(
    service: TemplatesDep, tenant_id: CurrentTenantId, actor: CurrentAppUser, data: TemplateCreate
) -> TemplateRead:
    return TemplateRead.model_validate(await service.create(tenant_id, actor, data))


@templates_router.get("", response_model=list[TemplateRead])
async def list_templates(
    service: TemplatesDep, tenant_id: CurrentTenantId
) -> list[TemplateRead]:
    return [TemplateRead.model_validate(t) for t in await service.list(tenant_id)]


@templates_router.get("/{template_id}", response_model=TemplateRead)
async def get_template(
    service: TemplatesDep, tenant_id: CurrentTenantId, template_id: UUID
) -> TemplateRead:
    return TemplateRead.model_validate(await service.get(tenant_id, template_id))


@templates_router.patch(
    "/{template_id}", response_model=TemplateRead, dependencies=[admin_only]
)
async def update_template(
    service: TemplatesDep, tenant_id: CurrentTenantId, template_id: UUID, data: TemplateUpdate
) -> TemplateRead:
    return TemplateRead.model_validate(await service.update(tenant_id, template_id, data))


# ---------------------------------------------------------------------- #
# Mensajes del expediente (tenant_admin y RH)
# ---------------------------------------------------------------------- #

router = APIRouter(
    prefix="/api/v1/candidates/{candidate_id}/messages",
    tags=["messaging"],
    dependencies=[Depends(require_role(Role.TENANT_ADMIN, Role.RH))],
)


def _messages(session: TenantScopedSession) -> MessageService:
    return MessageService(session)


MessagesDep = Annotated[MessageService, Depends(_messages)]


@router.post("", response_model=MessageRead, status_code=202)
async def send_message(
    service: MessagesDep,
    tenant_id: CurrentTenantId,
    actor: CurrentAppUser,
    candidate_id: UUID,
    data: SendMessageRequest,
) -> MessageRead:
    """Encola el mensaje (outbox); el worker lo entrega en <1 min. Útil para
    enviar el enlace mágico: pasa `variables: {"magic_link": "..."}`."""
    return MessageRead.model_validate(
        await service.queue_manual(tenant_id, actor, candidate_id, data)
    )


@router.get("", response_model=list[MessageRead])
async def list_candidate_messages(
    service: MessagesDep, tenant_id: CurrentTenantId, candidate_id: UUID
) -> list[MessageRead]:
    messages = await service.list_by_candidate(tenant_id, candidate_id)
    return [MessageRead.model_validate(m) for m in messages]
