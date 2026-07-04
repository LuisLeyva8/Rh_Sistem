from __future__ import annotations

import builtins
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.messaging.models import Message, MessageStatus, MessageTemplate


class MessageTemplateRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, template: MessageTemplate) -> MessageTemplate:
        self._session.add(template)
        await self._session.flush()
        await self._session.refresh(template)
        return template

    async def flush(self) -> None:
        await self._session.flush()

    async def get(self, tenant_id: UUID, template_id: UUID) -> MessageTemplate | None:
        result = await self._session.scalars(
            select(MessageTemplate).where(
                MessageTemplate.id == template_id, MessageTemplate.tenant_id == tenant_id
            )
        )
        return result.first()

    async def get_by_code(self, tenant_id: UUID, code: str) -> MessageTemplate | None:
        result = await self._session.scalars(
            select(MessageTemplate).where(
                MessageTemplate.code == code, MessageTemplate.tenant_id == tenant_id
            )
        )
        return result.first()

    async def list(self, tenant_id: UUID) -> builtins.list[MessageTemplate]:
        result = await self._session.scalars(
            select(MessageTemplate)
            .where(MessageTemplate.tenant_id == tenant_id)
            .order_by(MessageTemplate.code.asc())
        )
        return list(result)


class MessageRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, message: Message) -> Message:
        self._session.add(message)
        await self._session.flush()
        await self._session.refresh(message)
        return message

    async def flush(self) -> None:
        await self._session.flush()

    async def list_by_candidate(
        self, tenant_id: UUID, candidate_id: UUID
    ) -> builtins.list[Message]:
        result = await self._session.scalars(
            select(Message)
            .where(Message.candidate_id == candidate_id, Message.tenant_id == tenant_id)
            .order_by(Message.created_at.desc())
        )
        return list(result)

    async def list_queued(self, tenant_id: UUID, *, limit: int = 100) -> builtins.list[Message]:
        """Lote del outbox pendiente de entrega (más antiguo primero)."""
        result = await self._session.scalars(
            select(Message)
            .where(Message.tenant_id == tenant_id, Message.status == MessageStatus.QUEUED)
            .order_by(Message.created_at.asc())
            .limit(limit)
        )
        return list(result)
