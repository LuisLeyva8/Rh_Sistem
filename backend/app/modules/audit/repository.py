from __future__ import annotations

import builtins
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.models import AuditLog


class AuditLogRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_by_tenant(
        self, tenant_id: UUID, *, offset: int, limit: int
    ) -> tuple[builtins.list[AuditLog], int]:
        base = select(AuditLog).where(AuditLog.tenant_id == tenant_id)
        total = await self._session.scalar(
            select(func.count()).select_from(base.subquery())
        )
        rows = await self._session.scalars(
            base.order_by(AuditLog.created_at.desc()).offset(offset).limit(limit)
        )
        return list(rows), total or 0
