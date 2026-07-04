from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, UploadFile

from app.core.security.dependencies import CurrentTenantId, require_role
from app.core.security.keycloak import Role
from app.core.storage import StoragePort, get_storage
from app.db.session import TenantScopedSession
from app.modules.ai.queue import JobQueuePort, get_job_queue
from app.modules.candidates.repository import CandidateRepository
from app.modules.documents.models import DocumentType
from app.modules.documents.repository import DocumentRepository
from app.modules.documents.schemas import DocumentRead, DownloadUrlRead
from app.modules.documents.service import DocumentService
from app.modules.users.dependencies import CurrentAppUser

router = APIRouter(
    prefix="/api/v1",
    tags=["documents"],
    dependencies=[Depends(require_role(Role.TENANT_ADMIN, Role.RH))],
)


def _service(
    session: TenantScopedSession,
    storage: Annotated[StoragePort, Depends(get_storage)],
    queue: Annotated[JobQueuePort, Depends(get_job_queue)],
) -> DocumentService:
    return DocumentService(
        DocumentRepository(session), CandidateRepository(session), storage, queue
    )


ServiceDep = Annotated[DocumentService, Depends(_service)]


@router.post(
    "/candidates/{candidate_id}/documents", response_model=DocumentRead, status_code=201
)
async def upload_document(
    service: ServiceDep,
    tenant_id: CurrentTenantId,
    actor: CurrentAppUser,
    candidate_id: UUID,
    file: Annotated[UploadFile, File()],
    doc_type: Annotated[DocumentType, Form()] = DocumentType.CV,
) -> DocumentRead:
    """Sube un documento del candidato a MinIO (PDF/imagen/Word, máx 10 MB)."""
    data = await file.read()
    document = await service.upload(
        tenant_id,
        actor,
        candidate_id,
        doc_type=doc_type,
        file_name=file.filename or "archivo",
        content_type=file.content_type or "application/octet-stream",
        data=data,
    )
    return DocumentRead.model_validate(document)


@router.get("/candidates/{candidate_id}/documents", response_model=list[DocumentRead])
async def list_candidate_documents(
    service: ServiceDep, tenant_id: CurrentTenantId, candidate_id: UUID
) -> list[DocumentRead]:
    documents = await service.list_by_candidate(tenant_id, candidate_id)
    return [DocumentRead.model_validate(d) for d in documents]


@router.get("/documents/{document_id}/download", response_model=DownloadUrlRead)
async def get_download_url(
    service: ServiceDep, tenant_id: CurrentTenantId, document_id: UUID
) -> DownloadUrlRead:
    """URL presignada de 15 minutos contra el endpoint público de MinIO."""
    return DownloadUrlRead(url=await service.download_url(tenant_id, document_id))


@router.delete("/documents/{document_id}", status_code=204)
async def delete_document(
    service: ServiceDep, tenant_id: CurrentTenantId, document_id: UUID
) -> None:
    await service.delete(tenant_id, document_id)
