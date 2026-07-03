from __future__ import annotations

import builtins
from uuid import UUID

import structlog

from app.core.pagination import PageParams
from app.modules.users.models import AppUser
from app.modules.workflows.blocks import validate_block_config
from app.modules.workflows.exceptions import (
    TemplateNotEditableError,
    TemplateNotPublishableError,
    WorkflowTemplateNotFoundError,
)
from app.modules.workflows.models import (
    WorkflowTemplate,
    WorkflowTemplateBlock,
    WorkflowTemplateStatus,
)
from app.modules.workflows.repository import WorkflowTemplateRepository
from app.modules.workflows.schemas import BlockDefinition, TemplateCreate, TemplateUpdate

logger = structlog.get_logger(__name__)


class WorkflowTemplateService:
    def __init__(self, templates: WorkflowTemplateRepository) -> None:
        self._templates = templates

    async def create(
        self, tenant_id: UUID, actor: AppUser, data: TemplateCreate
    ) -> WorkflowTemplate:
        version = await self._templates.max_version(tenant_id, data.name) + 1
        template = WorkflowTemplate(
            tenant_id=tenant_id,
            created_by=actor.id,
            name=data.name,
            description=data.description,
            version=version,
        )
        created = await self._templates.add(template)
        logger.info(
            "workflow_template_created",
            template_id=str(created.id),
            tenant_id=str(tenant_id),
            version=version,
        )
        return created

    async def get(self, tenant_id: UUID, template_id: UUID) -> WorkflowTemplate:
        template = await self._templates.get(tenant_id, template_id)
        if template is None:
            raise WorkflowTemplateNotFoundError()
        return template

    async def get_blocks(
        self, tenant_id: UUID, template_id: UUID
    ) -> builtins.list[WorkflowTemplateBlock]:
        await self.get(tenant_id, template_id)
        return await self._templates.list_blocks(tenant_id, template_id)

    async def list(
        self,
        tenant_id: UUID,
        params: PageParams,
        *,
        status: WorkflowTemplateStatus | None = None,
    ) -> tuple[list[WorkflowTemplate], int]:
        return await self._templates.list(
            tenant_id, status=status, limit=params.size, offset=params.offset
        )

    def _ensure_draft(self, template: WorkflowTemplate) -> None:
        if template.status != WorkflowTemplateStatus.DRAFT:
            raise TemplateNotEditableError(template.status.value)

    async def update(
        self, tenant_id: UUID, template_id: UUID, data: TemplateUpdate
    ) -> WorkflowTemplate:
        template = await self.get(tenant_id, template_id)
        self._ensure_draft(template)
        for field, value in data.model_dump(exclude_unset=True).items():
            setattr(template, field, value)
        await self._templates.flush()
        return template

    async def replace_blocks(
        self, tenant_id: UUID, template_id: UUID, definitions: builtins.list[BlockDefinition]
    ) -> builtins.list[WorkflowTemplateBlock]:
        """Reemplaza la lista completa de bloques (solo en borrador). La
        posición la da el orden de la lista; cada config se valida y
        normaliza contra el schema de su tipo."""
        template = await self.get(tenant_id, template_id)
        self._ensure_draft(template)
        blocks = [
            WorkflowTemplateBlock(
                tenant_id=tenant_id,
                template_id=template.id,
                position=position,
                block_type=definition.block_type,
                execution_mode=definition.execution_mode,
                name=definition.name,
                config=validate_block_config(definition.block_type, definition.config),
            )
            for position, definition in enumerate(definitions)
        ]
        return await self._templates.replace_blocks(tenant_id, template_id, blocks)

    async def publish(self, tenant_id: UUID, template_id: UUID) -> WorkflowTemplate:
        template = await self.get(tenant_id, template_id)
        self._ensure_draft(template)
        blocks = await self._templates.list_blocks(tenant_id, template_id)
        if not blocks:
            raise TemplateNotPublishableError("template has no blocks")
        template.status = WorkflowTemplateStatus.PUBLISHED
        await self._templates.flush()
        logger.info("workflow_template_published", template_id=str(template_id))
        return template

    async def archive(self, tenant_id: UUID, template_id: UUID) -> WorkflowTemplate:
        template = await self.get(tenant_id, template_id)
        template.status = WorkflowTemplateStatus.ARCHIVED
        await self._templates.flush()
        return template

    async def new_version(
        self, tenant_id: UUID, template_id: UUID, actor: AppUser
    ) -> WorkflowTemplate:
        """Clona la plantilla (bloques incluidos) como borrador con la
        siguiente versión. Las instancias en curso no se ven afectadas:
        usan su snapshot."""
        source = await self.get(tenant_id, template_id)
        version = await self._templates.max_version(tenant_id, source.name) + 1
        clone = await self._templates.add(
            WorkflowTemplate(
                tenant_id=tenant_id,
                created_by=actor.id,
                name=source.name,
                description=source.description,
                version=version,
            )
        )
        source_blocks = await self._templates.list_blocks(tenant_id, template_id)
        clone_blocks = [
            WorkflowTemplateBlock(
                tenant_id=tenant_id,
                template_id=clone.id,
                position=block.position,
                block_type=block.block_type,
                execution_mode=block.execution_mode,
                name=block.name,
                config=block.config,
            )
            for block in source_blocks
        ]
        if clone_blocks:
            await self._templates.replace_blocks(tenant_id, clone.id, clone_blocks)
        logger.info(
            "workflow_template_new_version", source_id=str(template_id), clone_id=str(clone.id)
        )
        return clone

    async def delete_draft(self, tenant_id: UUID, template_id: UUID) -> None:
        template = await self.get(tenant_id, template_id)
        self._ensure_draft(template)
        await self._templates.delete(template)
