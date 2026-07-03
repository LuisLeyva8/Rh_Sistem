from __future__ import annotations

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.ai.models import AiOperation, TenantUsageMetric


class UsageMetricRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    def add(self, metric: TenantUsageMetric) -> None:
        self._session.add(metric)

    async def flush(self) -> None:
        await self._session.flush()

    async def summary(self, tenant_id: UUID) -> list[dict[str, object]]:
        """Agregado por operación: llamadas y tokens consumidos."""
        result = await self._session.execute(
            select(
                TenantUsageMetric.operation,
                func.count().label("calls"),
                func.coalesce(func.sum(TenantUsageMetric.input_tokens), 0).label(
                    "input_tokens"
                ),
                func.coalesce(func.sum(TenantUsageMetric.output_tokens), 0).label(
                    "output_tokens"
                ),
            )
            .where(TenantUsageMetric.tenant_id == tenant_id)
            .group_by(TenantUsageMetric.operation)
        )
        return [
            {
                "operation": AiOperation(row.operation),
                "calls": row.calls,
                "input_tokens": row.input_tokens,
                "output_tokens": row.output_tokens,
            }
            for row in result
        ]
