from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.core.pagination import PageParams
from app.modules.job_applications.models import JobApplicationStatus


class JobApplicationFilterParams(PageParams):
    status: JobApplicationStatus | None = None
    vacancy_id: UUID | None = None


class JobApplicationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    vacancy_id: UUID
    full_name: str
    email: str
    phone: str | None
    cv_file_name: str
    status: JobApplicationStatus
    rejection_reason: str | None
    candidate_id: UUID | None
    created_at: datetime


class RejectRequest(BaseModel):
    reason: str | None = Field(default=None, max_length=2000)


class ApproveResponse(BaseModel):
    candidate_id: UUID


class CvDownloadUrlRead(BaseModel):
    url: str
