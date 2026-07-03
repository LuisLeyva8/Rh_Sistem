from __future__ import annotations

import builtins
from decimal import Decimal
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.exams.models import ExamResult, ExamResultStatus, ExamStatus, TechnicalExam


class TechnicalExamRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, exam: TechnicalExam) -> TechnicalExam:
        self._session.add(exam)
        await self._session.flush()
        await self._session.refresh(exam)
        return exam

    async def flush(self) -> None:
        await self._session.flush()

    async def get(self, tenant_id: UUID, exam_id: UUID) -> TechnicalExam | None:
        result = await self._session.scalars(
            select(TechnicalExam).where(
                TechnicalExam.id == exam_id, TechnicalExam.tenant_id == tenant_id
            )
        )
        return result.first()

    async def list_by_vacancy(
        self, tenant_id: UUID, vacancy_id: UUID
    ) -> builtins.list[TechnicalExam]:
        result = await self._session.scalars(
            select(TechnicalExam)
            .where(
                TechnicalExam.vacancy_id == vacancy_id,
                TechnicalExam.tenant_id == tenant_id,
                TechnicalExam.status != ExamStatus.ARCHIVED,
            )
            .order_by(TechnicalExam.created_at.desc())
        )
        return list(result)


class ExamResultRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, result: ExamResult) -> ExamResult:
        self._session.add(result)
        await self._session.flush()
        await self._session.refresh(result)
        return result

    async def flush(self) -> None:
        await self._session.flush()

    async def get(self, tenant_id: UUID, result_id: UUID) -> ExamResult | None:
        result = await self._session.scalars(
            select(ExamResult).where(
                ExamResult.id == result_id, ExamResult.tenant_id == tenant_id
            )
        )
        return result.first()

    async def list_by_candidate(
        self, tenant_id: UUID, candidate_id: UUID
    ) -> builtins.list[ExamResult]:
        result = await self._session.scalars(
            select(ExamResult)
            .where(
                ExamResult.candidate_id == candidate_id, ExamResult.tenant_id == tenant_id
            )
            .order_by(ExamResult.created_at.desc())
        )
        return list(result)

    async def has_open(self, tenant_id: UUID, candidate_id: UUID, exam_id: UUID) -> bool:
        """Pendiente o enviada sin calificar para el mismo examen."""
        result = await self._session.scalar(
            select(func.count()).where(
                ExamResult.tenant_id == tenant_id,
                ExamResult.candidate_id == candidate_id,
                ExamResult.exam_id == exam_id,
                ExamResult.status.in_(
                    [ExamResultStatus.PENDING, ExamResultStatus.SUBMITTED]
                ),
            )
        )
        return bool(result)

    async def latest_graded_score(
        self, tenant_id: UUID, candidate_id: UUID
    ) -> Decimal | None:
        result = await self._session.scalars(
            select(ExamResult.score)
            .where(
                ExamResult.tenant_id == tenant_id,
                ExamResult.candidate_id == candidate_id,
                ExamResult.status == ExamResultStatus.GRADED,
            )
            .order_by(ExamResult.graded_at.desc())
        )
        return result.first()
