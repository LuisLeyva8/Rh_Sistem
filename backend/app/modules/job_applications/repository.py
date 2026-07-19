from __future__ import annotations

import builtins
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.job_applications.models import JobApplication, JobApplicationStatus


class JobApplicationRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, application: JobApplication) -> JobApplication:
        self._session.add(application)
        await self._session.flush()
        await self._session.refresh(application)
        return application

    async def get(self, tenant_id: UUID, application_id: UUID) -> JobApplication | None:
        result = await self._session.scalars(
            select(JobApplication).where(
                JobApplication.id == application_id, JobApplication.tenant_id == tenant_id
            )
        )
        return result.first()

    async def list_for_vacancy(
        self, tenant_id: UUID, vacancy_id: UUID, *, status: JobApplicationStatus | None = None
    ) -> builtins.list[JobApplication]:
        query = select(JobApplication).where(
            JobApplication.tenant_id == tenant_id, JobApplication.vacancy_id == vacancy_id
        )
        if status is not None:
            query = query.where(JobApplication.status == status)
        result = await self._session.scalars(query.order_by(JobApplication.created_at.desc()))
        return list(result)

    async def list_for_tenant(
        self,
        tenant_id: UUID,
        *,
        status: JobApplicationStatus | None,
        vacancy_id: UUID | None,
        limit: int,
        offset: int,
    ) -> tuple[builtins.list[JobApplication], int]:
        query = select(JobApplication).where(JobApplication.tenant_id == tenant_id)
        if status is not None:
            query = query.where(JobApplication.status == status)
        if vacancy_id is not None:
            query = query.where(JobApplication.vacancy_id == vacancy_id)
        total = await self._session.scalar(select(func.count()).select_from(query.subquery()))
        result = await self._session.scalars(
            query.order_by(JobApplication.created_at.desc()).limit(limit).offset(offset)
        )
        return list(result), total or 0
