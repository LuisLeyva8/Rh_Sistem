from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.core.pagination import PageParams
from app.modules.workflows.models import (
    BlockType,
    ExecutionMode,
    WorkflowInstanceStatus,
    WorkflowStepStatus,
    WorkflowTemplateStatus,
)


class TemplateFilterParams(PageParams):
    status: WorkflowTemplateStatus | None = None


class TemplateCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)


class TemplateUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)


class BlockDefinition(BaseModel):
    """Definición de un bloque al armar la plantilla. La posición la da el
    orden de la lista; la config se valida contra el schema del tipo."""

    block_type: BlockType
    execution_mode: ExecutionMode
    name: str = Field(min_length=1, max_length=200)
    config: dict[str, Any] = Field(default_factory=dict)


class BlocksReplaceRequest(BaseModel):
    blocks: list[BlockDefinition] = Field(min_length=1, max_length=50)


class BlockRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    position: int
    block_type: BlockType
    execution_mode: ExecutionMode
    name: str
    config: dict[str, Any]


class TemplateRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    tenant_id: UUID
    created_by: UUID
    name: str
    description: str | None
    version: int
    status: WorkflowTemplateStatus
    created_at: datetime


class TemplateDetailRead(TemplateRead):
    blocks: list[BlockRead]


class StepRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    position: int
    block_type: BlockType
    execution_mode: ExecutionMode
    name: str
    config: dict[str, Any]
    status: WorkflowStepStatus
    started_at: datetime | None
    completed_at: datetime | None
    completed_by: UUID | None
    comment: str | None


class InstanceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    candidate_id: UUID
    vacancy_id: UUID
    template_id: UUID | None
    template_name: str
    template_version: int
    status: WorkflowInstanceStatus
    current_position: int | None
    completed_at: datetime | None
    created_at: datetime


class InstanceDetailRead(InstanceRead):
    steps: list[StepRead]


class AdvanceRequest(BaseModel):
    comment: str | None = Field(default=None, max_length=2000)
