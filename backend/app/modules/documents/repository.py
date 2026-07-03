from __future__ import annotations

import builtins
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.documents.models import Document


class DocumentRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, document: Document) -> Document:
        self._session.add(document)
        await self._session.flush()
        await self._session.refresh(document)
        return document

    async def get(self, tenant_id: UUID, document_id: UUID) -> Document | None:
        result = await self._session.scalars(
            select(Document).where(Document.id == document_id, Document.tenant_id == tenant_id)
        )
        return result.first()

    async def list_by_candidate(
        self, tenant_id: UUID, candidate_id: UUID
    ) -> builtins.list[Document]:
        result = await self._session.scalars(
            select(Document)
            .where(Document.candidate_id == candidate_id, Document.tenant_id == tenant_id)
            .order_by(Document.created_at.desc())
        )
        return list(result)

    async def delete(self, document: Document) -> None:
        await self._session.delete(document)
        await self._session.flush()
