from datetime import datetime
from typing import Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.modules.messaging.models import EmailDesign, MessageStatus, MessageTrigger
from app.modules.workflows.blocks import MessageChannel


class TemplateCreate(BaseModel):
    code: str = Field(min_length=1, max_length=100, pattern=r"^[a-z0-9_-]+$")
    name: str = Field(min_length=1, max_length=200)
    channel: MessageChannel = MessageChannel.EMAIL
    subject: str | None = Field(default=None, max_length=500)
    body: str = Field(min_length=1, max_length=20000)
    design: EmailDesign = EmailDesign.CLASSIC


class TemplateUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    channel: MessageChannel | None = None
    subject: str | None = Field(default=None, max_length=500)
    body: str | None = Field(default=None, min_length=1, max_length=20000)
    design: EmailDesign | None = None
    is_active: bool | None = None


class TemplateRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    code: str
    name: str
    channel: MessageChannel
    subject: str | None
    body: str
    design: EmailDesign
    is_active: bool
    created_at: datetime


class SendMessageRequest(BaseModel):
    """Envío desde el expediente: con `template_code` se usa la plantilla
    (canal incluido); sin ella, mensaje ad-hoc con `body` (+`subject` en
    email). `variables` alimenta $placeholders (ej. magic_link)."""

    template_code: str | None = Field(default=None, min_length=1, max_length=100)
    channel: MessageChannel | None = None
    subject: str | None = Field(default=None, max_length=500)
    body: str | None = Field(default=None, min_length=1, max_length=20000)
    variables: dict[str, str] = Field(default_factory=dict)

    @model_validator(mode="after")
    def template_or_body(self) -> Self:
        if self.template_code is None:
            if self.body is None or self.channel is None:
                raise ValueError("either template_code or (channel + body) is required")
        elif self.body is not None:
            raise ValueError("body is not allowed when template_code is set")
        return self


class MessageRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    candidate_id: UUID
    template_id: UUID | None
    channel: MessageChannel
    recipient: str
    subject: str | None
    body: str
    design: EmailDesign
    status: MessageStatus
    trigger: MessageTrigger
    error: str | None
    sent_at: datetime | None
    created_by: UUID | None
    created_at: datetime
