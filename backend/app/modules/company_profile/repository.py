from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.company_profile.models import TenantPublicProfile


class CompanyProfileRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get(self, tenant_id: UUID) -> TenantPublicProfile | None:
        return await self._session.get(TenantPublicProfile, tenant_id)

    async def add(self, profile: TenantPublicProfile) -> TenantPublicProfile:
        self._session.add(profile)
        await self._session.flush()
        await self._session.refresh(profile)
        return profile
