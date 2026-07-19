from datetime import datetime
from decimal import Decimal
from typing import Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.core.pagination import PageParams
from app.modules.vacancies.models import (
    ContractType,
    RecruitmentSource,
    Seniority,
    VacancyStatus,
    WorkMode,
)


class VacancyFilterParams(PageParams):
    status: VacancyStatus | None = None
    assigned_recruiter_id: UUID | None = None


class VacancyCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    area: str | None = None
    department: str | None = None
    location: str | None = Field(default=None, max_length=200)
    description: str = Field(min_length=1)
    requirements: str | None = None
    salary_min: Decimal | None = Field(default=None, ge=0)
    salary_max: Decimal | None = Field(default=None, ge=0)
    currency: str = Field(default="MXN", min_length=3, max_length=3)
    contract_type: ContractType
    work_mode: WorkMode
    seniority: Seniority
    competencies: list[str] = Field(default_factory=list)
    technologies: list[str] = Field(default_factory=list)
    positions_count: int = Field(default=1, ge=1)
    source: RecruitmentSource = RecruitmentSource.MANUAL
    is_public: bool = False
    opens_at: datetime | None = None
    closes_at: datetime | None = None
    assigned_recruiter_id: UUID | None = None
    workflow_template_id: UUID | None = None

    @model_validator(mode="after")
    def validate_salary_range(self) -> Self:
        if (
            self.salary_min is not None
            and self.salary_max is not None
            and self.salary_max < self.salary_min
        ):
            raise ValueError("salary_max must be >= salary_min")
        return self


class VacancyUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    area: str | None = None
    department: str | None = None
    location: str | None = Field(default=None, max_length=200)
    description: str | None = Field(default=None, min_length=1)
    requirements: str | None = None
    salary_min: Decimal | None = Field(default=None, ge=0)
    salary_max: Decimal | None = Field(default=None, ge=0)
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    contract_type: ContractType | None = None
    work_mode: WorkMode | None = None
    seniority: Seniority | None = None
    competencies: list[str] | None = None
    technologies: list[str] | None = None
    positions_count: int | None = Field(default=None, ge=1)
    source: RecruitmentSource | None = None
    is_public: bool | None = None
    status: VacancyStatus | None = None
    opens_at: datetime | None = None
    closes_at: datetime | None = None
    assigned_recruiter_id: UUID | None = None
    workflow_template_id: UUID | None = None


class VacancyRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    tenant_id: UUID
    created_by: UUID
    assigned_recruiter_id: UUID | None
    title: str
    area: str | None
    department: str | None
    location: str | None
    description: str
    requirements: str | None
    salary_min: Decimal | None
    salary_max: Decimal | None
    currency: str
    contract_type: ContractType
    work_mode: WorkMode
    seniority: Seniority
    competencies: list[str]
    technologies: list[str]
    positions_count: int
    source: RecruitmentSource
    is_public: bool
    status: VacancyStatus
    opens_at: datetime | None
    closes_at: datetime | None
    workflow_template_id: UUID | None
    created_at: datetime
