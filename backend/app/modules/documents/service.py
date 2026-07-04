from __future__ import annotations

import builtins
import re
from uuid import UUID, uuid4

import structlog

from app.core.storage import StoragePort
from app.core.uploads import validate_file_signature
from app.modules.ai.queue import JobQueuePort
from app.modules.candidates.exceptions import CandidateNotFoundError
from app.modules.candidates.repository import CandidateRepository
from app.modules.documents.exceptions import (
    DocumentNotFoundError,
    FileTooLargeError,
    UnsupportedFileTypeError,
)
from app.modules.documents.models import Document, DocumentType
from app.modules.documents.repository import DocumentRepository
from app.modules.users.models import AppUser

logger = structlog.get_logger(__name__)

MAX_FILE_BYTES = 10 * 1024 * 1024  # 10 MB

ALLOWED_CONTENT_TYPES = [
    "application/pdf",
    "image/jpeg",
    "image/png",
    "application/msword",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
]


def _safe_filename(name: str) -> str:
    base = name.rsplit("/", 1)[-1].rsplit("\\", 1)[-1]
    return re.sub(r"[^A-Za-z0-9._-]", "_", base)[:120] or "archivo"


class DocumentService:
    def __init__(
        self,
        documents: DocumentRepository,
        candidates: CandidateRepository,
        storage: StoragePort,
        queue: JobQueuePort | None = None,
    ) -> None:
        self._documents = documents
        self._candidates = candidates
        self._storage = storage
        self._queue = queue

    async def upload(
        self,
        tenant_id: UUID,
        actor: AppUser,
        candidate_id: UUID,
        *,
        doc_type: DocumentType,
        file_name: str,
        content_type: str,
        data: bytes,
    ) -> Document:
        if await self._candidates.get(tenant_id, candidate_id) is None:
            raise CandidateNotFoundError()
        if content_type not in ALLOWED_CONTENT_TYPES:
            raise UnsupportedFileTypeError(content_type, ALLOWED_CONTENT_TYPES)
        if len(data) > MAX_FILE_BYTES:
            raise FileTooLargeError(len(data), MAX_FILE_BYTES)
        validate_file_signature(content_type, data)

        safe_name = _safe_filename(file_name)
        object_key = f"{tenant_id}/{candidate_id}/{uuid4()}-{safe_name}"
        await self._storage.put_object(object_key, data, content_type)
        document = await self._documents.add(
            Document(
                tenant_id=tenant_id,
                candidate_id=candidate_id,
                uploaded_by=actor.id,
                doc_type=doc_type,
                file_name=safe_name,
                content_type=content_type,
                size_bytes=len(data),
                object_key=object_key,
            )
        )
        logger.info(
            "document_uploaded",
            document_id=str(document.id),
            candidate_id=str(candidate_id),
            doc_type=doc_type.value,
            size_bytes=len(data),
        )
        # Subir un CV en PDF dispara el análisis IA en el worker (Fase 6);
        # al terminar completa el paso `ai_analysis` del workflow si aplica.
        if (
            self._queue is not None
            and doc_type == DocumentType.CV
            and content_type == "application/pdf"
        ):
            await self._queue.enqueue(
                "analyze_candidate_cv",
                tenant_id=str(tenant_id),
                candidate_id=str(candidate_id),
            )
        return document

    async def list_by_candidate(
        self, tenant_id: UUID, candidate_id: UUID
    ) -> builtins.list[Document]:
        if await self._candidates.get(tenant_id, candidate_id) is None:
            raise CandidateNotFoundError()
        return await self._documents.list_by_candidate(tenant_id, candidate_id)

    async def download_url(self, tenant_id: UUID, document_id: UUID) -> str:
        document = await self._documents.get(tenant_id, document_id)
        if document is None:
            raise DocumentNotFoundError()
        return await self._storage.presigned_get_url(
            document.object_key, filename=document.file_name
        )

    async def delete(self, tenant_id: UUID, document_id: UUID) -> None:
        document = await self._documents.get(tenant_id, document_id)
        if document is None:
            raise DocumentNotFoundError()
        await self._storage.remove_object(document.object_key)
        await self._documents.delete(document)
        logger.info("document_deleted", document_id=str(document_id))
