from __future__ import annotations

import builtins
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.interviews.models import Interview, InterviewEvaluation


class InterviewRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, interview: Interview) -> Interview:
        self._session.add(interview)
        await self._session.flush()
        await self._session.refresh(interview)
        return interview

    async def flush(self) -> None:
        await self._session.flush()

    async def get(self, tenant_id: UUID, interview_id: UUID) -> Interview | None:
        result = await self._session.scalars(
            select(Interview).where(
                Interview.id == interview_id, Interview.tenant_id == tenant_id
            )
        )
        return result.first()

    async def list_by_candidate(
        self, tenant_id: UUID, candidate_id: UUID
    ) -> builtins.list[Interview]:
        result = await self._session.scalars(
            select(Interview)
            .where(Interview.candidate_id == candidate_id, Interview.tenant_id == tenant_id)
            .order_by(Interview.scheduled_at.desc())
        )
        return list(result)

    async def list_by_interviewer(
        self, tenant_id: UUID, interviewer_id: UUID
    ) -> builtins.list[Interview]:
        result = await self._session.scalars(
            select(Interview)
            .where(
                Interview.interviewer_id == interviewer_id,
                Interview.tenant_id == tenant_id,
            )
            .order_by(Interview.scheduled_at.desc())
        )
        return list(result)

    async def exists_for_candidate_and_interviewer(
        self, tenant_id: UUID, candidate_id: UUID, interviewer_id: UUID
    ) -> bool:
        result = await self._session.scalars(
            select(Interview.id).where(
                Interview.candidate_id == candidate_id,
                Interview.interviewer_id == interviewer_id,
                Interview.tenant_id == tenant_id,
            )
        )
        return result.first() is not None

    async def exists_for_vacancy_and_interviewer(
        self, tenant_id: UUID, vacancy_id: UUID, interviewer_id: UUID
    ) -> bool:
        result = await self._session.scalars(
            select(Interview.id).where(
                Interview.vacancy_id == vacancy_id,
                Interview.interviewer_id == interviewer_id,
                Interview.tenant_id == tenant_id,
            )
        )
        return result.first() is not None


class EvaluationRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, evaluation: InterviewEvaluation) -> InterviewEvaluation:
        self._session.add(evaluation)
        await self._session.flush()
        await self._session.refresh(evaluation)
        return evaluation

    async def list_by_interview(
        self, tenant_id: UUID, interview_id: UUID
    ) -> builtins.list[InterviewEvaluation]:
        result = await self._session.scalars(
            select(InterviewEvaluation)
            .where(
                InterviewEvaluation.interview_id == interview_id,
                InterviewEvaluation.tenant_id == tenant_id,
            )
            .order_by(InterviewEvaluation.created_at.asc())
        )
        return list(result)

    async def exists_for_evaluator(
        self, tenant_id: UUID, interview_id: UUID, evaluator_id: UUID
    ) -> bool:
        result = await self._session.scalars(
            select(InterviewEvaluation.id).where(
                InterviewEvaluation.interview_id == interview_id,
                InterviewEvaluation.evaluator_id == evaluator_id,
                InterviewEvaluation.tenant_id == tenant_id,
            )
        )
        return result.first() is not None

    async def get_by_evaluator(
        self, tenant_id: UUID, interview_id: UUID, evaluator_id: UUID
    ) -> InterviewEvaluation | None:
        result = await self._session.scalars(
            select(InterviewEvaluation).where(
                InterviewEvaluation.interview_id == interview_id,
                InterviewEvaluation.evaluator_id == evaluator_id,
                InterviewEvaluation.tenant_id == tenant_id,
            )
        )
        return result.first()
