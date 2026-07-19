from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field

from app.core.pagination import PageParams
from app.modules.company_profile.models import ProfileMode
from app.modules.vacancies.models import ContractType, Seniority, WorkMode


class PublicJobFilterParams(PageParams):
    category: str | None = None
    location: str | None = None
    seniority: Seniority | None = None
    contract_type: ContractType | None = None
    work_mode: WorkMode | None = None
    salary_min: Decimal | None = Field(default=None, ge=0)
    salary_max: Decimal | None = Field(default=None, ge=0)
    posted_after: datetime | None = None
    q: str | None = Field(default=None, max_length=200)


class PublicCompanyBlock(BaseModel):
    slug: str
    name: str
    logo_url: str | None


class PublicVacancySummary(BaseModel):
    id: UUID
    title: str
    area: str | None
    location: str | None
    seniority: Seniority
    contract_type: ContractType
    work_mode: WorkMode
    salary_min: Decimal | None
    salary_max: Decimal | None
    currency: str
    created_at: datetime
    company: PublicCompanyBlock | None


class PublicVacancyRead(PublicVacancySummary):
    description: str
    requirements: str | None


class PublicCompanyRead(BaseModel):
    slug: str
    name: str
    logo_url: str | None
    mode: ProfileMode
    html_content: str | None
    blocks: list[dict[str, Any]]
    open_positions: list[PublicVacancySummary]


class ApplyResponse(BaseModel):
    message: str
