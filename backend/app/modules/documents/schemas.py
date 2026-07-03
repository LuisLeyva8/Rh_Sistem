from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.modules.documents.models import DocumentType


class DocumentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    candidate_id: UUID
    uploaded_by: UUID | None
    doc_type: DocumentType
    file_name: str
    content_type: str
    size_bytes: int
    created_at: datetime


class DownloadUrlRead(BaseModel):
    url: str
    expires_in_seconds: int = 900
