from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.modules.audit.models import AuditActorType


class AuditLogRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    tenant_id: UUID | None
    actor_type: AuditActorType
    actor_id: str | None
    actor_email: str | None
    method: str
    path: str
    status_code: int
    ip: str | None
    created_at: datetime
