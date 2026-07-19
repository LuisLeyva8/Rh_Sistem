from datetime import datetime
from enum import StrEnum
from uuid import UUID, uuid4

from sqlalchemy import BigInteger, DateTime, ForeignKey, Index, Text, func
from sqlalchemy import Enum as SAEnum
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class AiOperation(StrEnum):
    CV_ANALYSIS = "cv_analysis"
    EXAM_GENERATION = "exam_generation"
    EXAM_GRADING = "exam_grading"
    RANKING_EXPLANATION = "ranking_explanation"
    EXAM_OCR = "exam_ocr"
    FACE_VERIFICATION = "face_verification"


class TenantUsageMetric(Base):
    """Consumo de IA por tenant, una fila por llamada al modelo (append-only).
    Base para facturación/límites por plan en fases posteriores."""

    __tablename__ = "tenant_usage_metric"
    __table_args__ = (
        Index("ix_tenant_usage_metric_tenant_operation", "tenant_id", "operation"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(ForeignKey("tenant.id", ondelete="RESTRICT"))

    operation: Mapped[AiOperation] = mapped_column(
        SAEnum(AiOperation, name="ai_operation", values_callable=lambda e: [m.value for m in e])
    )
    model: Mapped[str] = mapped_column(Text)
    prompt_version: Mapped[str] = mapped_column(Text)
    input_tokens: Mapped[int] = mapped_column(BigInteger)
    output_tokens: Mapped[int] = mapped_column(BigInteger)
    # Recurso al que aplicó la llamada (candidato, examen, resultado...).
    resource_id: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True))

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
