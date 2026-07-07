from datetime import datetime
from enum import StrEnum
from uuid import UUID, uuid4

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Text, UniqueConstraint
from sqlalchemy import Enum as SAEnum
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin
from app.modules.workflows.blocks import MessageChannel


class MessageStatus(StrEnum):
    QUEUED = "queued"
    SENT = "sent"
    FAILED = "failed"


class MessageTrigger(StrEnum):
    MANUAL = "manual"
    WORKFLOW = "workflow"
    RULE = "rule"


class EmailDesign(StrEnum):
    CLASSIC = "classic"
    MODERN = "modern"
    MINIMAL = "minimal"


def _enum(enum_cls: type[StrEnum], name: str) -> SAEnum:
    return SAEnum(enum_cls, name=name, values_callable=lambda e: [m.value for m in e])


class MessageTemplate(TimestampMixin, Base):
    """Plantilla de mensaje del tenant. `body`/`subject` usan $variables de
    string.Template (candidate_name, vacancy_title, magic_link…); las que no
    se resuelvan quedan literales (safe_substitute), nunca rompen el envío."""

    __tablename__ = "message_template"
    __table_args__ = (
        UniqueConstraint("tenant_id", "code", name="uq_message_template_tenant_code"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(ForeignKey("tenant.id", ondelete="RESTRICT"))
    created_by: Mapped[UUID | None] = mapped_column(
        ForeignKey("app_user.id", ondelete="SET NULL")
    )

    # Identificador estable que referencian bloques de workflow y reglas.
    code: Mapped[str] = mapped_column(Text)
    name: Mapped[str] = mapped_column(Text)
    channel: Mapped[MessageChannel] = mapped_column(_enum(MessageChannel, "message_channel"))
    # Solo email; whatsapp/sms lo ignoran.
    subject: Mapped[str | None] = mapped_column(Text)
    body: Mapped[str] = mapped_column(Text)
    design: Mapped[EmailDesign] = mapped_column(
        _enum(EmailDesign, "email_design"),
        default=EmailDesign.CLASSIC,
        server_default="classic",
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")


class Message(TimestampMixin, Base):
    """Mensaje del expediente del candidato (outbox transaccional): se crea
    `queued` en la misma transacción que lo origina y el cron del worker lo
    entrega vía el puerto de envío. Todo envío queda registrado aquí."""

    __tablename__ = "message"
    __table_args__ = (
        Index("ix_message_tenant_candidate", "tenant_id", "candidate_id"),
        # Escaneo del outbox por el worker.
        Index("ix_message_tenant_status", "tenant_id", "status"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(ForeignKey("tenant.id", ondelete="RESTRICT"))
    candidate_id: Mapped[UUID] = mapped_column(
        ForeignKey("candidate.id", ondelete="CASCADE"), index=True
    )
    template_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("message_template.id", ondelete="SET NULL")
    )
    created_by: Mapped[UUID | None] = mapped_column(
        ForeignKey("app_user.id", ondelete="SET NULL")
    )

    channel: Mapped[MessageChannel] = mapped_column(_enum(MessageChannel, "message_channel"))
    # Email o teléfono según el canal, congelado al encolar.
    recipient: Mapped[str] = mapped_column(Text)
    subject: Mapped[str | None] = mapped_column(Text)
    body: Mapped[str] = mapped_column(Text)
    design: Mapped[EmailDesign] = mapped_column(
        _enum(EmailDesign, "email_design"),
        default=EmailDesign.CLASSIC,
        server_default="classic",
    )

    status: Mapped[MessageStatus] = mapped_column(
        _enum(MessageStatus, "message_status"),
        default=MessageStatus.QUEUED,
        server_default="queued",
    )
    trigger: Mapped[MessageTrigger] = mapped_column(_enum(MessageTrigger, "message_trigger"))
    error: Mapped[str | None] = mapped_column(Text)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
