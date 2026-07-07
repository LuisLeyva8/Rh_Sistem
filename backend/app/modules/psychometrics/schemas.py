from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.core.pagination import PageParams
from app.modules.psychometrics.models import ResultStatus


class TestFilterParams(PageParams):
    is_active: bool | None = None
    # scope: all (global + del tenant), global, tenant
    scope: str | None = Field(default=None, pattern="^(all|global|tenant)$")


class TestCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    instructions: str | None = Field(default=None, max_length=5000)
    time_limit_minutes: int | None = Field(default=None, ge=5, le=480)
    questions: list[dict[str, Any]] = Field(min_length=1)


class TestUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    instructions: str | None = Field(default=None, max_length=5000)
    time_limit_minutes: int | None = Field(default=None, ge=5, le=480)
    questions: list[dict[str, Any]] | None = Field(default=None, min_length=1)
    is_active: bool | None = None


class TestRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    tenant_id: UUID | None
    name: str
    description: str | None
    instructions: str | None
    time_limit_minutes: int | None
    is_active: bool
    created_at: datetime


class TestDetailRead(TestRead):
    questions: list[dict[str, Any]]


class AssignRequest(BaseModel):
    test_id: UUID
    expires_in_days: int = Field(default=7, ge=1, le=30)


class AssignmentRead(BaseModel):
    """Respuesta de la asignación. `magic_link` incluye el token en claro:
    solo se muestra aquí; en BD queda únicamente el hash."""

    result_id: UUID
    test_id: UUID
    test_name: str
    magic_link: str
    token_expires_at: datetime


class ResultRead(BaseModel):
    """`questions_snapshot` y `answers` viajan aquí porque este endpoint
    solo lo consume RH/tenant_admin (nunca el candidato): permite reconstruir
    la revisión pregunta-por-pregunta sin un endpoint aparte."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    candidate_id: UUID
    test_id: UUID | None
    test_name: str
    status: ResultStatus
    questions_snapshot: list[dict[str, Any]]
    answers: dict[str, Any] | None
    score: Decimal | None
    assigned_by: UUID | None
    completed_at: datetime | None
    created_at: datetime
