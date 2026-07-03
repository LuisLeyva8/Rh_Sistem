from __future__ import annotations

import builtins
from decimal import Decimal
from uuid import UUID

from sqlalchemy import ColumnElement, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.psychometrics.models import PsychometricResult, PsychometricTest, ResultStatus


class PsychometricTestRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, test: PsychometricTest) -> PsychometricTest:
        self._session.add(test)
        await self._session.flush()
        await self._session.refresh(test)
        return test

    async def flush(self) -> None:
        await self._session.flush()

    async def get_visible(self, tenant_id: UUID, test_id: UUID) -> PsychometricTest | None:
        """Prueba global o del tenant (lectura/aplicación)."""
        result = await self._session.scalars(
            select(PsychometricTest).where(
                PsychometricTest.id == test_id,
                or_(
                    PsychometricTest.tenant_id == tenant_id,
                    PsychometricTest.tenant_id.is_(None),
                ),
            )
        )
        return result.first()

    async def get_global(self, test_id: UUID) -> PsychometricTest | None:
        result = await self._session.scalars(
            select(PsychometricTest).where(
                PsychometricTest.id == test_id, PsychometricTest.tenant_id.is_(None)
            )
        )
        return result.first()

    async def list_visible(
        self,
        tenant_id: UUID,
        *,
        is_active: bool | None,
        scope: str | None,
        limit: int,
        offset: int,
    ) -> tuple[list[PsychometricTest], int]:
        where: ColumnElement[bool]
        if scope == "global":
            where = PsychometricTest.tenant_id.is_(None)
        elif scope == "tenant":
            where = PsychometricTest.tenant_id == tenant_id
        else:
            where = or_(
                PsychometricTest.tenant_id == tenant_id, PsychometricTest.tenant_id.is_(None)
            )
        query = select(PsychometricTest).where(where)
        if is_active is not None:
            query = query.where(PsychometricTest.is_active == is_active)
        total = await self._session.scalar(select(func.count()).select_from(query.subquery()))
        result = await self._session.scalars(
            query.order_by(PsychometricTest.created_at.desc()).limit(limit).offset(offset)
        )
        return list(result), total or 0

    async def list_global(
        self, *, is_active: bool | None, limit: int, offset: int
    ) -> tuple[list[PsychometricTest], int]:
        query = select(PsychometricTest).where(PsychometricTest.tenant_id.is_(None))
        if is_active is not None:
            query = query.where(PsychometricTest.is_active == is_active)
        total = await self._session.scalar(select(func.count()).select_from(query.subquery()))
        result = await self._session.scalars(
            query.order_by(PsychometricTest.created_at.desc()).limit(limit).offset(offset)
        )
        return list(result), total or 0


class PsychometricResultRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, result: PsychometricResult) -> PsychometricResult:
        self._session.add(result)
        await self._session.flush()
        await self._session.refresh(result)
        return result

    async def flush(self) -> None:
        await self._session.flush()

    async def get(self, tenant_id: UUID, result_id: UUID) -> PsychometricResult | None:
        result = await self._session.scalars(
            select(PsychometricResult).where(
                PsychometricResult.id == result_id, PsychometricResult.tenant_id == tenant_id
            )
        )
        return result.first()

    async def list_by_candidate(
        self, tenant_id: UUID, candidate_id: UUID
    ) -> builtins.list[PsychometricResult]:
        result = await self._session.scalars(
            select(PsychometricResult)
            .where(
                PsychometricResult.candidate_id == candidate_id,
                PsychometricResult.tenant_id == tenant_id,
            )
            .order_by(PsychometricResult.created_at.desc())
        )
        return list(result)

    async def has_pending(self, tenant_id: UUID, candidate_id: UUID, test_id: UUID) -> bool:
        result = await self._session.scalar(
            select(func.count()).where(
                PsychometricResult.tenant_id == tenant_id,
                PsychometricResult.candidate_id == candidate_id,
                PsychometricResult.test_id == test_id,
                PsychometricResult.status == ResultStatus.PENDING,
            )
        )
        return bool(result)

    async def latest_completed_score(
        self, tenant_id: UUID, candidate_id: UUID
    ) -> Decimal | None:
        result = await self._session.scalars(
            select(PsychometricResult.score)
            .where(
                PsychometricResult.tenant_id == tenant_id,
                PsychometricResult.candidate_id == candidate_id,
                PsychometricResult.status == ResultStatus.COMPLETED,
            )
            .order_by(PsychometricResult.completed_at.desc())
        )
        return result.first()
