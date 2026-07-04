"""Mensajería: plantillas por tenant y outbox del expediente.

Los mensajes se crean `queued` en la MISMA transacción que los origina
(registro manual, bloque de workflow, regla) y el cron del worker los
entrega vía `MessageSenderPort` — outbox transaccional: nada se envía si la
transacción hace rollback, y ningún envío queda fuera del expediente.
"""
from __future__ import annotations

import builtins
from string import Template
from uuid import UUID

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.candidates.exceptions import CandidateNotFoundError
from app.modules.candidates.models import Candidate
from app.modules.candidates.repository import CandidateRepository
from app.modules.messaging.exceptions import (
    DuplicateTemplateCodeError,
    MessageTemplateNotFoundError,
    NoRecipientError,
)
from app.modules.messaging.models import Message, MessageTemplate, MessageTrigger
from app.modules.messaging.repository import MessageRepository, MessageTemplateRepository
from app.modules.messaging.schemas import SendMessageRequest, TemplateCreate, TemplateUpdate
from app.modules.users.models import AppUser
from app.modules.vacancies.repository import VacancyRepository
from app.modules.workflows.blocks import MessageChannel

logger = structlog.get_logger(__name__)


def render(text: str, variables: dict[str, str]) -> str:
    """$variables de string.Template; las no resueltas quedan literales."""
    return Template(text).safe_substitute(variables)


def resolve_recipient(candidate: Candidate, channel: MessageChannel) -> str | None:
    if channel == MessageChannel.EMAIL:
        return candidate.email
    if channel == MessageChannel.WHATSAPP:
        return candidate.whatsapp or candidate.phone
    return candidate.phone


class TemplateService:
    def __init__(self, templates: MessageTemplateRepository) -> None:
        self._templates = templates

    async def create(
        self, tenant_id: UUID, actor: AppUser, data: TemplateCreate
    ) -> MessageTemplate:
        if await self._templates.get_by_code(tenant_id, data.code) is not None:
            raise DuplicateTemplateCodeError(data.code)
        template = await self._templates.add(
            MessageTemplate(tenant_id=tenant_id, created_by=actor.id, **data.model_dump())
        )
        logger.info(
            "message_template_created", template_id=str(template.id), code=template.code
        )
        return template

    async def get(self, tenant_id: UUID, template_id: UUID) -> MessageTemplate:
        template = await self._templates.get(tenant_id, template_id)
        if template is None:
            raise MessageTemplateNotFoundError()
        return template

    async def list(self, tenant_id: UUID) -> builtins.list[MessageTemplate]:
        return await self._templates.list(tenant_id)

    async def update(
        self, tenant_id: UUID, template_id: UUID, data: TemplateUpdate
    ) -> MessageTemplate:
        template = await self.get(tenant_id, template_id)
        for field, value in data.model_dump(exclude_unset=True).items():
            setattr(template, field, value)
        await self._templates.flush()
        return template


class MessageService:
    def __init__(self, session: AsyncSession) -> None:
        self._templates = MessageTemplateRepository(session)
        self._messages = MessageRepository(session)
        self._candidates = CandidateRepository(session)
        self._vacancies = VacancyRepository(session)

    async def _base_variables(self, candidate: Candidate) -> dict[str, str]:
        vacancy = await self._vacancies.get(candidate.tenant_id, candidate.vacancy_id)
        return {
            "candidate_name": candidate.full_name,
            "candidate_email": candidate.email,
            "vacancy_title": vacancy.title if vacancy is not None else "",
        }

    async def queue_from_template(
        self,
        candidate: Candidate,
        *,
        template_code: str,
        trigger: MessageTrigger,
        created_by: UUID | None = None,
        variables: dict[str, str] | None = None,
    ) -> Message:
        """Encola un mensaje de plantilla. Lanza si la plantilla no existe /
        está inactiva o el candidato no tiene contacto para el canal — el
        que llama decide si eso es error del request (manual) o solo
        bitácora (workflow/regla)."""
        template = await self._templates.get_by_code(candidate.tenant_id, template_code)
        if template is None or not template.is_active:
            raise MessageTemplateNotFoundError()
        recipient = resolve_recipient(candidate, template.channel)
        if recipient is None:
            raise NoRecipientError(template.channel.value)

        rendered_vars = {**await self._base_variables(candidate), **(variables or {})}
        message = await self._messages.add(
            Message(
                tenant_id=candidate.tenant_id,
                candidate_id=candidate.id,
                template_id=template.id,
                created_by=created_by,
                channel=template.channel,
                recipient=recipient,
                subject=render(template.subject, rendered_vars) if template.subject else None,
                body=render(template.body, rendered_vars),
                trigger=trigger,
            )
        )
        logger.info(
            "message_queued",
            message_id=str(message.id),
            candidate_id=str(candidate.id),
            template_code=template_code,
            channel=template.channel.value,
            trigger=trigger.value,
        )
        return message

    async def queue_manual(
        self, tenant_id: UUID, actor: AppUser, candidate_id: UUID, data: SendMessageRequest
    ) -> Message:
        candidate = await self._candidates.get(tenant_id, candidate_id)
        if candidate is None:
            raise CandidateNotFoundError()
        if data.template_code is not None:
            return await self.queue_from_template(
                candidate,
                template_code=data.template_code,
                trigger=MessageTrigger.MANUAL,
                created_by=actor.id,
                variables=data.variables,
            )

        assert data.channel is not None and data.body is not None  # validado en el schema
        recipient = resolve_recipient(candidate, data.channel)
        if recipient is None:
            raise NoRecipientError(data.channel.value)
        rendered_vars = {**await self._base_variables(candidate), **data.variables}
        message = await self._messages.add(
            Message(
                tenant_id=tenant_id,
                candidate_id=candidate.id,
                created_by=actor.id,
                channel=data.channel,
                recipient=recipient,
                subject=render(data.subject, rendered_vars) if data.subject else None,
                body=render(data.body, rendered_vars),
                trigger=MessageTrigger.MANUAL,
            )
        )
        logger.info(
            "message_queued",
            message_id=str(message.id),
            candidate_id=str(candidate.id),
            channel=data.channel.value,
            trigger="manual",
        )
        return message

    async def list_by_candidate(
        self, tenant_id: UUID, candidate_id: UUID
    ) -> builtins.list[Message]:
        if await self._candidates.get(tenant_id, candidate_id) is None:
            raise CandidateNotFoundError()
        return await self._messages.list_by_candidate(tenant_id, candidate_id)
