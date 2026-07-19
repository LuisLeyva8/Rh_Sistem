from __future__ import annotations

import builtins
from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import Row, Select, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.company_profile.models import TenantPublicProfile
from app.modules.tenants.models import Tenant
from app.modules.vacancies.models import (
    ContractType,
    Seniority,
    Vacancy,
    VacancyStatus,
    WorkMode,
)


class PublicJobRepository:
    """Consultas de la bolsa de trabajo pública: cruzan TODOS los tenants
    (no hay `tenant_id` de contexto — el visitante no tiene sesión), así que
    corren sobre `PlatformSession` y filtran explícitamente por columna
    (`is_public`, `status`, `accepts_public_applications`) en vez de RLS."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    def _published_query(self) -> Select[tuple[Vacancy, Tenant, TenantPublicProfile]]:
        return (
            select(Vacancy, Tenant, TenantPublicProfile)
            .join(Tenant, Tenant.id == Vacancy.tenant_id)
            .join(TenantPublicProfile, TenantPublicProfile.tenant_id == Vacancy.tenant_id)
            .where(
                Vacancy.is_public.is_(True),
                Vacancy.status == VacancyStatus.OPEN,
                TenantPublicProfile.accepts_public_applications.is_(True),
            )
        )

    def _filtered(
        self,
        *,
        category: str | None,
        location: str | None,
        seniority: Seniority | None,
        contract_type: ContractType | None,
        work_mode: WorkMode | None,
        salary_min: Decimal | None,
        salary_max: Decimal | None,
        posted_after: datetime | None,
        q: str | None,
    ) -> Select[tuple[Vacancy, Tenant, TenantPublicProfile]]:
        query = self._published_query()
        if category:
            query = query.where(Vacancy.area.ilike(f"%{category}%"))
        if location:
            query = query.where(Vacancy.location.ilike(f"%{location}%"))
        if seniority is not None:
            query = query.where(Vacancy.seniority == seniority)
        if contract_type is not None:
            query = query.where(Vacancy.contract_type == contract_type)
        if work_mode is not None:
            query = query.where(Vacancy.work_mode == work_mode)
        if salary_min is not None:
            query = query.where(
                or_(Vacancy.salary_max.is_(None), Vacancy.salary_max >= salary_min)
            )
        if salary_max is not None:
            query = query.where(
                or_(Vacancy.salary_min.is_(None), Vacancy.salary_min <= salary_max)
            )
        if posted_after is not None:
            query = query.where(Vacancy.created_at >= posted_after)
        if q:
            like = f"%{q}%"
            query = query.where(or_(Vacancy.title.ilike(like), Vacancy.description.ilike(like)))
        return query

    async def list(
        self,
        *,
        category: str | None,
        location: str | None,
        seniority: Seniority | None,
        contract_type: ContractType | None,
        work_mode: WorkMode | None,
        salary_min: Decimal | None,
        salary_max: Decimal | None,
        posted_after: datetime | None,
        q: str | None,
        limit: int,
        offset: int,
    ) -> tuple[builtins.list[Row[tuple[Vacancy, Tenant, TenantPublicProfile]]], int]:
        query = self._filtered(
            category=category,
            location=location,
            seniority=seniority,
            contract_type=contract_type,
            work_mode=work_mode,
            salary_min=salary_min,
            salary_max=salary_max,
            posted_after=posted_after,
            q=q,
        )
        total = await self._session.scalar(select(func.count()).select_from(query.subquery()))
        result = await self._session.execute(
            query.order_by(Vacancy.created_at.desc()).limit(limit).offset(offset)
        )
        return list(result.all()), total or 0

    async def get(
        self, vacancy_id: UUID
    ) -> Row[tuple[Vacancy, Tenant, TenantPublicProfile]] | None:
        result = await self._session.execute(
            self._published_query().where(Vacancy.id == vacancy_id)
        )
        return result.first()

    async def get_open_accepting(self, vacancy_id: UUID) -> Vacancy | None:
        """Para el flujo de postulación: solo exige vacante pública+abierta y
        que el tenant acepte postulaciones — no requiere perfil publicado
        (una empresa puede recibir CVs sin exponer su página)."""
        result = await self._session.scalars(
            select(Vacancy)
            .join(TenantPublicProfile, TenantPublicProfile.tenant_id == Vacancy.tenant_id)
            .where(
                Vacancy.id == vacancy_id,
                Vacancy.is_public.is_(True),
                Vacancy.status == VacancyStatus.OPEN,
                TenantPublicProfile.accepts_public_applications.is_(True),
            )
        )
        return result.first()

    async def list_open_for_tenant(
        self, tenant_id: UUID, *, limit: int = 50
    ) -> builtins.list[Vacancy]:
        result = await self._session.scalars(
            select(Vacancy)
            .where(
                Vacancy.tenant_id == tenant_id,
                Vacancy.is_public.is_(True),
                Vacancy.status == VacancyStatus.OPEN,
            )
            .order_by(Vacancy.created_at.desc())
            .limit(limit)
        )
        return list(result)
