from uuid import UUID

from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.vacancies.models import Vacancy, VacancyStatus


class VacancyRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, vacancy: Vacancy) -> Vacancy:
        self._session.add(vacancy)
        await self._session.flush()
        await self._session.refresh(vacancy)
        return vacancy

    async def get(self, tenant_id: UUID, vacancy_id: UUID) -> Vacancy | None:
        result = await self._session.scalars(
            select(Vacancy).where(Vacancy.id == vacancy_id, Vacancy.tenant_id == tenant_id)
        )
        return result.first()

    def _filtered(
        self,
        tenant_id: UUID,
        *,
        status: VacancyStatus | None,
        assigned_recruiter_id: UUID | None,
    ) -> Select[tuple[Vacancy]]:
        query = select(Vacancy).where(Vacancy.tenant_id == tenant_id)
        if status is not None:
            query = query.where(Vacancy.status == status)
        if assigned_recruiter_id is not None:
            query = query.where(Vacancy.assigned_recruiter_id == assigned_recruiter_id)
        return query

    async def list(
        self,
        tenant_id: UUID,
        *,
        status: VacancyStatus | None,
        assigned_recruiter_id: UUID | None,
        limit: int,
        offset: int,
    ) -> tuple[list[Vacancy], int]:
        query = self._filtered(
            tenant_id, status=status, assigned_recruiter_id=assigned_recruiter_id
        )
        total = await self._session.scalar(
            select(func.count()).select_from(query.subquery())
        )
        result = await self._session.scalars(
            query.order_by(Vacancy.created_at.desc()).limit(limit).offset(offset)
        )
        return list(result), total or 0
