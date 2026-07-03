from __future__ import annotations

import builtins
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.workflows.models import (
    WorkflowInstance,
    WorkflowInstanceStep,
    WorkflowTemplate,
    WorkflowTemplateBlock,
    WorkflowTemplateStatus,
)


class WorkflowTemplateRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, template: WorkflowTemplate) -> WorkflowTemplate:
        self._session.add(template)
        await self._session.flush()
        await self._session.refresh(template)
        return template

    async def flush(self) -> None:
        await self._session.flush()

    async def get(self, tenant_id: UUID, template_id: UUID) -> WorkflowTemplate | None:
        result = await self._session.scalars(
            select(WorkflowTemplate).where(
                WorkflowTemplate.id == template_id, WorkflowTemplate.tenant_id == tenant_id
            )
        )
        return result.first()

    async def list(
        self,
        tenant_id: UUID,
        *,
        status: WorkflowTemplateStatus | None,
        limit: int,
        offset: int,
    ) -> tuple[list[WorkflowTemplate], int]:
        query = select(WorkflowTemplate).where(WorkflowTemplate.tenant_id == tenant_id)
        if status is not None:
            query = query.where(WorkflowTemplate.status == status)
        total = await self._session.scalar(select(func.count()).select_from(query.subquery()))
        result = await self._session.scalars(
            query.order_by(WorkflowTemplate.created_at.desc()).limit(limit).offset(offset)
        )
        return list(result), total or 0

    async def max_version(self, tenant_id: UUID, name: str) -> int:
        result = await self._session.scalar(
            select(func.max(WorkflowTemplate.version)).where(
                WorkflowTemplate.tenant_id == tenant_id, WorkflowTemplate.name == name
            )
        )
        return result or 0

    async def delete(self, template: WorkflowTemplate) -> None:
        await self._session.delete(template)
        await self._session.flush()

    async def list_blocks(
        self, tenant_id: UUID, template_id: UUID
    ) -> builtins.list[WorkflowTemplateBlock]:
        result = await self._session.scalars(
            select(WorkflowTemplateBlock)
            .where(
                WorkflowTemplateBlock.template_id == template_id,
                WorkflowTemplateBlock.tenant_id == tenant_id,
            )
            .order_by(WorkflowTemplateBlock.position.asc())
        )
        return list(result)

    async def replace_blocks(
        self,
        tenant_id: UUID,
        template_id: UUID,
        blocks: builtins.list[WorkflowTemplateBlock],
    ) -> builtins.list[WorkflowTemplateBlock]:
        existing = await self.list_blocks(tenant_id, template_id)
        for block in existing:
            await self._session.delete(block)
        await self._session.flush()
        self._session.add_all(blocks)
        await self._session.flush()
        return await self.list_blocks(tenant_id, template_id)


class WorkflowInstanceRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, instance: WorkflowInstance) -> WorkflowInstance:
        self._session.add(instance)
        await self._session.flush()
        await self._session.refresh(instance)
        return instance

    def add_steps(self, steps: builtins.list[WorkflowInstanceStep]) -> None:
        self._session.add_all(steps)

    async def flush(self) -> None:
        await self._session.flush()

    async def get_by_candidate(
        self, tenant_id: UUID, candidate_id: UUID
    ) -> WorkflowInstance | None:
        result = await self._session.scalars(
            select(WorkflowInstance).where(
                WorkflowInstance.candidate_id == candidate_id,
                WorkflowInstance.tenant_id == tenant_id,
            )
        )
        return result.first()

    async def list_steps(
        self, tenant_id: UUID, instance_id: UUID
    ) -> builtins.list[WorkflowInstanceStep]:
        result = await self._session.scalars(
            select(WorkflowInstanceStep)
            .where(
                WorkflowInstanceStep.instance_id == instance_id,
                WorkflowInstanceStep.tenant_id == tenant_id,
            )
            .order_by(WorkflowInstanceStep.position.asc())
        )
        return list(result)
