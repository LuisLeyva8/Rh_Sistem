from __future__ import annotations

import builtins
import re
from datetime import UTC, datetime
from uuid import UUID, uuid4

import structlog
from sqlalchemy.exc import IntegrityError

from app.core.storage import StoragePort
from app.core.uploads import validate_file_signature
from app.modules.candidates.schemas import CandidateCreate
from app.modules.candidates.service import CandidateService
from app.modules.documents.exceptions import FileTooLargeError, UnsupportedFileTypeError
from app.modules.documents.models import Document, DocumentType
from app.modules.documents.repository import DocumentRepository
from app.modules.job_applications.exceptions import (
    ApplicationNotPendingError,
    DuplicateApplicationError,
    JobApplicationNotFoundError,
)
from app.modules.job_applications.models import JobApplication, JobApplicationStatus
from app.modules.job_applications.repository import JobApplicationRepository
from app.modules.users.models import AppUser
from app.modules.vacancies.models import RecruitmentSource, Vacancy

logger = structlog.get_logger(__name__)

MAX_CV_BYTES = 10 * 1024 * 1024  # 10 MB, mismo límite que documents/service.py
ALLOWED_CV_TYPES = [
    "application/pdf",
    "application/msword",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
]


def _safe_filename(name: str) -> str:
    base = name.rsplit("/", 1)[-1].rsplit("\\", 1)[-1]
    return re.sub(r"[^A-Za-z0-9._-]", "_", base)[:120] or "cv"


class JobApplicationService:
    def __init__(
        self,
        applications: JobApplicationRepository,
        storage: StoragePort,
        candidate_service: CandidateService | None = None,
        documents: DocumentRepository | None = None,
    ) -> None:
        self._applications = applications
        self._storage = storage
        self._candidate_service = candidate_service
        self._documents = documents

    async def apply(
        self,
        vacancy: Vacancy,
        *,
        full_name: str,
        email: str,
        phone: str | None,
        file_name: str,
        content_type: str,
        data: bytes,
    ) -> JobApplication:
        """Alta pública sin cuenta: solo crea el registro de staging (nunca
        un `Candidate`) — queda pendiente de aprobación humana."""
        if content_type not in ALLOWED_CV_TYPES:
            raise UnsupportedFileTypeError(content_type, ALLOWED_CV_TYPES)
        if len(data) > MAX_CV_BYTES:
            raise FileTooLargeError(len(data), MAX_CV_BYTES)
        validate_file_signature(content_type, data)

        safe_name = _safe_filename(file_name)
        object_key = f"applications/{vacancy.tenant_id}/{vacancy.id}/{uuid4()}-{safe_name}"
        await self._storage.put_object(object_key, data, content_type)

        application = JobApplication(
            tenant_id=vacancy.tenant_id,
            vacancy_id=vacancy.id,
            full_name=full_name,
            email=email,
            phone=phone,
            cv_object_key=object_key,
            cv_file_name=safe_name,
            cv_content_type=content_type,
            cv_size_bytes=len(data),
        )
        try:
            created = await self._applications.add(application)
        except IntegrityError as exc:
            raise DuplicateApplicationError() from exc
        logger.info(
            "job_application_received",
            application_id=str(created.id),
            vacancy_id=str(vacancy.id),
            tenant_id=str(vacancy.tenant_id),
        )
        return created

    async def get(self, tenant_id: UUID, application_id: UUID) -> JobApplication:
        application = await self._applications.get(tenant_id, application_id)
        if application is None:
            raise JobApplicationNotFoundError()
        return application

    async def list_for_vacancy(
        self, tenant_id: UUID, vacancy_id: UUID, *, status: JobApplicationStatus | None = None
    ) -> builtins.list[JobApplication]:
        return await self._applications.list_for_vacancy(tenant_id, vacancy_id, status=status)

    async def list_for_tenant(
        self,
        tenant_id: UUID,
        *,
        status: JobApplicationStatus | None,
        vacancy_id: UUID | None,
        limit: int,
        offset: int,
    ) -> tuple[builtins.list[JobApplication], int]:
        return await self._applications.list_for_tenant(
            tenant_id, status=status, vacancy_id=vacancy_id, limit=limit, offset=offset
        )

    async def download_url(self, tenant_id: UUID, application_id: UUID) -> str:
        application = await self.get(tenant_id, application_id)
        return await self._storage.presigned_get_url(
            application.cv_object_key, filename=application.cv_file_name
        )

    async def approve(
        self, tenant_id: UUID, application_id: UUID, actor: AppUser
    ) -> JobApplication:
        assert self._candidate_service is not None and self._documents is not None
        application = await self.get(tenant_id, application_id)
        if application.status != JobApplicationStatus.PENDING:
            raise ApplicationNotPendingError()

        candidate = await self._candidate_service.register(
            tenant_id,
            actor,
            CandidateCreate(
                vacancy_id=application.vacancy_id,
                full_name=application.full_name,
                email=application.email,
                phone=application.phone,
                source=RecruitmentSource.PUBLIC_BOARD,
                notify_candidate=True,
            ),
        )
        # El CV ya está en el bucket (subido al postularse): se enlaza al
        # expediente sin volver a subirlo.
        await self._documents.add(
            Document(
                tenant_id=tenant_id,
                candidate_id=candidate.id,
                uploaded_by=actor.id,
                doc_type=DocumentType.CV,
                file_name=application.cv_file_name,
                content_type=application.cv_content_type,
                size_bytes=application.cv_size_bytes,
                object_key=application.cv_object_key,
            )
        )
        application.status = JobApplicationStatus.APPROVED
        application.reviewed_by = actor.id
        application.reviewed_at = datetime.now(UTC)
        application.candidate_id = candidate.id
        logger.info(
            "job_application_approved",
            application_id=str(application.id),
            candidate_id=str(candidate.id),
        )
        return application

    async def reject(
        self, tenant_id: UUID, application_id: UUID, actor: AppUser, reason: str | None
    ) -> JobApplication:
        application = await self.get(tenant_id, application_id)
        if application.status != JobApplicationStatus.PENDING:
            raise ApplicationNotPendingError()
        application.status = JobApplicationStatus.REJECTED
        application.rejection_reason = reason
        application.reviewed_by = actor.id
        application.reviewed_at = datetime.now(UTC)
        logger.info("job_application_rejected", application_id=str(application.id))
        return application
