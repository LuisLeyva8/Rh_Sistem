from datetime import datetime
from enum import StrEnum
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, Index, Integer, Text, UniqueConstraint, text
from sqlalchemy import Enum as SAEnum
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin


class WorkflowTemplateStatus(StrEnum):
    DRAFT = "draft"
    PUBLISHED = "published"
    ARCHIVED = "archived"


class BlockType(StrEnum):
    """Catálogo tipado de bloques de workflow. Cada tipo tiene un schema
    Pydantic de config y un mapeo a estados del candidato (ver blocks.py)."""

    CV_RECEPTION = "cv_reception"
    AI_ANALYSIS = "ai_analysis"
    SEND_MESSAGE = "send_message"
    PSYCHOMETRIC_TEST = "psychometric_test"
    TECHNICAL_EXAM = "technical_exam"
    INTERVIEW = "interview"
    DOCUMENT_REQUEST = "document_request"
    EVALUATION_CAPTURE = "evaluation_capture"
    REFERENCE_CHECK = "reference_check"
    JOB_OFFER = "job_offer"
    HIRING = "hiring"
    REJECTION = "rejection"


class ExecutionMode(StrEnum):
    AUTOMATIC = "automatic"
    MANUAL = "manual"


class WorkflowInstanceStatus(StrEnum):
    ACTIVE = "active"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class WorkflowStepStatus(StrEnum):
    PENDING = "pending"
    ACTIVE = "active"
    COMPLETED = "completed"
    SKIPPED = "skipped"


def _enum(enum_cls: type[StrEnum], name: str) -> SAEnum:
    return SAEnum(enum_cls, name=name, values_callable=lambda e: [m.value for m in e])


class WorkflowTemplate(TimestampMixin, Base):
    __tablename__ = "workflow_template"
    __table_args__ = (
        UniqueConstraint("tenant_id", "name", "version", name="uq_workflow_template_name_version"),
        Index("ix_workflow_template_tenant_status", "tenant_id", "status"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(ForeignKey("tenant.id", ondelete="RESTRICT"))
    created_by: Mapped[UUID] = mapped_column(ForeignKey("app_user.id", ondelete="RESTRICT"))

    name: Mapped[str] = mapped_column(Text)
    description: Mapped[str | None] = mapped_column(Text)
    version: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    status: Mapped[WorkflowTemplateStatus] = mapped_column(
        _enum(WorkflowTemplateStatus, "workflow_template_status"),
        default=WorkflowTemplateStatus.DRAFT,
        server_default="draft",
    )


class WorkflowTemplateBlock(TimestampMixin, Base):
    __tablename__ = "workflow_template_block"
    __table_args__ = (
        UniqueConstraint("template_id", "position", name="uq_workflow_block_position"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(ForeignKey("tenant.id", ondelete="RESTRICT"))
    template_id: Mapped[UUID] = mapped_column(
        ForeignKey("workflow_template.id", ondelete="CASCADE"), index=True
    )

    position: Mapped[int] = mapped_column(Integer)
    block_type: Mapped[BlockType] = mapped_column(_enum(BlockType, "workflow_block_type"))
    execution_mode: Mapped[ExecutionMode] = mapped_column(_enum(ExecutionMode, "execution_mode"))
    name: Mapped[str] = mapped_column(Text)
    # Config específica del tipo de bloque, validada por su schema Pydantic
    # (blocks.py) antes de persistir.
    config: Mapped[dict[str, Any]] = mapped_column(
        JSONB, default=dict, server_default=text("'{}'::jsonb")
    )


class WorkflowInstance(TimestampMixin, Base):
    """Snapshot inmutable del flujo por candidato: editar o archivar la
    plantilla no afecta procesos en curso."""

    __tablename__ = "workflow_instance"
    __table_args__ = (
        UniqueConstraint("candidate_id", name="uq_workflow_instance_candidate"),
        Index("ix_workflow_instance_tenant_status", "tenant_id", "status"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(ForeignKey("tenant.id", ondelete="RESTRICT"))
    candidate_id: Mapped[UUID] = mapped_column(ForeignKey("candidate.id", ondelete="CASCADE"))
    vacancy_id: Mapped[UUID] = mapped_column(ForeignKey("vacancy.id", ondelete="RESTRICT"))
    template_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("workflow_template.id", ondelete="SET NULL")
    )

    template_name: Mapped[str] = mapped_column(Text)
    template_version: Mapped[int] = mapped_column(Integer)
    snapshot: Mapped[dict[str, Any]] = mapped_column(JSONB)

    status: Mapped[WorkflowInstanceStatus] = mapped_column(
        _enum(WorkflowInstanceStatus, "workflow_instance_status"),
        default=WorkflowInstanceStatus.ACTIVE,
        server_default="active",
    )
    # Posición del paso activo; NULL cuando la instancia terminó.
    current_position: Mapped[int | None] = mapped_column(Integer)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class WorkflowInstanceStep(TimestampMixin, Base):
    __tablename__ = "workflow_instance_step"
    __table_args__ = (
        UniqueConstraint("instance_id", "position", name="uq_workflow_step_position"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(ForeignKey("tenant.id", ondelete="RESTRICT"))
    instance_id: Mapped[UUID] = mapped_column(
        ForeignKey("workflow_instance.id", ondelete="CASCADE"), index=True
    )

    position: Mapped[int] = mapped_column(Integer)
    block_type: Mapped[BlockType] = mapped_column(_enum(BlockType, "workflow_block_type"))
    execution_mode: Mapped[ExecutionMode] = mapped_column(_enum(ExecutionMode, "execution_mode"))
    name: Mapped[str] = mapped_column(Text)
    config: Mapped[dict[str, Any]] = mapped_column(
        JSONB, default=dict, server_default=text("'{}'::jsonb")
    )

    status: Mapped[WorkflowStepStatus] = mapped_column(
        _enum(WorkflowStepStatus, "workflow_step_status"),
        default=WorkflowStepStatus.PENDING,
        server_default="pending",
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_by: Mapped[UUID | None] = mapped_column(
        ForeignKey("app_user.id", ondelete="SET NULL")
    )
    comment: Mapped[str | None] = mapped_column(Text)
