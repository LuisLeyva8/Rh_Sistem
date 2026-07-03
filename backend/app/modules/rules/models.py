from datetime import datetime
from enum import StrEnum
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Text, func
from sqlalchemy import Enum as SAEnum
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin


class RuleEventType(StrEnum):
    # Se evalúa tras cada transición manual de estado del candidato.
    STATE_CHANGED = "state_changed"
    # Se evalúa periódicamente por el cron del worker (reglas temporales,
    # ej. "sin respuesta en 3 días → recordatorio").
    SCHEDULE = "schedule"


class RuleOutcome(StrEnum):
    SUCCESS = "success"
    SKIPPED = "skipped"
    ERROR = "error"


def _enum(enum_cls: type[StrEnum], name: str) -> SAEnum:
    return SAEnum(enum_cls, name=name, values_callable=lambda e: [m.value for m in e])


class Rule(TimestampMixin, Base):
    """Regla de negocio configurable: condición JSONB → acción JSONB.

    `condition` es un árbol all/any con hojas {field, op, value} sobre campos
    whitelisted del candidato; `action` es una acción tipada (ver conditions.py
    y schemas.py). Ambas se validan con Pydantic antes de persistir."""

    __tablename__ = "rule"
    __table_args__ = (Index("ix_rule_tenant_event", "tenant_id", "event_type"),)

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(ForeignKey("tenant.id", ondelete="RESTRICT"))
    # Alcance opcional: si es NULL la regla aplica a todas las vacantes.
    vacancy_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("vacancy.id", ondelete="CASCADE")
    )
    created_by: Mapped[UUID] = mapped_column(ForeignKey("app_user.id", ondelete="RESTRICT"))

    name: Mapped[str] = mapped_column(Text)
    description: Mapped[str | None] = mapped_column(Text)
    event_type: Mapped[RuleEventType] = mapped_column(_enum(RuleEventType, "rule_event_type"))
    condition: Mapped[dict[str, Any]] = mapped_column(JSONB)
    action: Mapped[dict[str, Any]] = mapped_column(JSONB)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")


class RuleExecutionLog(Base):
    """Bitácora append-only de ejecuciones de reglas (auditoría y dedupe:
    una regla se ejecuta a lo más una vez por candidato)."""

    __tablename__ = "rule_execution_log"
    __table_args__ = (
        Index("ix_rule_execution_log_rule_candidate", "rule_id", "candidate_id"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(ForeignKey("tenant.id", ondelete="RESTRICT"))
    rule_id: Mapped[UUID] = mapped_column(ForeignKey("rule.id", ondelete="CASCADE"))
    candidate_id: Mapped[UUID] = mapped_column(ForeignKey("candidate.id", ondelete="CASCADE"))

    outcome: Mapped[RuleOutcome] = mapped_column(_enum(RuleOutcome, "rule_outcome"))
    detail: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
