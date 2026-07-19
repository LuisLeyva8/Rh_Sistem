from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.tenants.models import SubscriptionPlan, Tenant


class PlanRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, plan: SubscriptionPlan) -> SubscriptionPlan:
        self._session.add(plan)
        await self._session.flush()
        await self._session.refresh(plan)
        return plan

    async def get(self, plan_id: UUID) -> SubscriptionPlan | None:
        return await self._session.get(SubscriptionPlan, plan_id)

    async def list(self, *, limit: int, offset: int) -> tuple[list[SubscriptionPlan], int]:
        total = await self._session.scalar(select(func.count()).select_from(SubscriptionPlan))
        result = await self._session.scalars(
            select(SubscriptionPlan)
            .order_by(SubscriptionPlan.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(result), total or 0


class TenantRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, tenant: Tenant) -> Tenant:
        self._session.add(tenant)
        await self._session.flush()
        await self._session.refresh(tenant)
        return tenant

    async def get(self, tenant_id: UUID) -> Tenant | None:
        return await self._session.get(Tenant, tenant_id)

    async def get_by_slug(self, slug: str) -> Tenant | None:
        result = await self._session.scalars(select(Tenant).where(Tenant.slug == slug))
        return result.first()

    async def list(self, *, limit: int, offset: int) -> tuple[list[Tenant], int]:
        total = await self._session.scalar(select(func.count()).select_from(Tenant))
        result = await self._session.scalars(
            select(Tenant).order_by(Tenant.created_at.desc()).limit(limit).offset(offset)
        )
        return list(result), total or 0
