from __future__ import annotations

import builtins
from decimal import Decimal
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.candidates.models import Candidate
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
        self, tenant_id: UUID, vacancy_id: UUID, *, include_archived: bool = False
    ) -> builtins.list[TechnicalExam]:
        conditions = [
            TechnicalExam.vacancy_id == vacancy_id,
            TechnicalExam.tenant_id == tenant_id,
        ]
        if not include_archived:
            conditions.append(TechnicalExam.status != ExamStatus.ARCHIVED)
        result = await self._session.scalars(
            select(TechnicalExam).where(*conditions).order_by(TechnicalExam.created_at.desc())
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
        """Pendiente, enviada o en revisión manual para el mismo examen."""
        result = await self._session.scalar(
            select(func.count()).where(
                ExamResult.tenant_id == tenant_id,
                ExamResult.candidate_id == candidate_id,
                ExamResult.exam_id == exam_id,
                ExamResult.status.in_(
                    [
                        ExamResultStatus.PENDING,
                        ExamResultStatus.SUBMITTED,
                        ExamResultStatus.PENDING_REVIEW,
                    ]
                ),
            )
        )
        return bool(result)

    async def has_assignments(self, tenant_id: UUID, exam_id: UUID) -> bool:
        """True si el examen ya tiene alguna aplicación no cancelada."""
        result = await self._session.scalar(
            select(func.count()).where(
                ExamResult.tenant_id == tenant_id,
                ExamResult.exam_id == exam_id,
                ExamResult.status != ExamResultStatus.CANCELLED,
            )
        )
        return bool(result)

    async def list_pending_review(
        self, tenant_id: UUID
    ) -> builtins.list[tuple[ExamResult, str]]:
        result = await self._session.execute(
            select(ExamResult, Candidate.full_name)
            .join(Candidate, Candidate.id == ExamResult.candidate_id)
            .where(
                ExamResult.tenant_id == tenant_id,
                ExamResult.status == ExamResultStatus.PENDING_REVIEW,
            )
            .order_by(ExamResult.submitted_at)
        )
        return [(row[0], row[1]) for row in result.all()]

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
