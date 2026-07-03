from __future__ import annotations

import builtins
from uuid import UUID

from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.candidates.models import (
    Candidate,
    CandidateNote,
    CandidateState,
    CandidateStateHistory,
)


class CandidateRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, candidate: Candidate) -> Candidate:
        self._session.add(candidate)
        await self._session.flush()
        await self._session.refresh(candidate)
        return candidate

    async def flush(self) -> None:
        await self._session.flush()

    async def get(self, tenant_id: UUID, candidate_id: UUID) -> Candidate | None:
        result = await self._session.scalars(
            select(Candidate).where(
                Candidate.id == candidate_id, Candidate.tenant_id == tenant_id
            )
        )
        return result.first()

    def _filtered(
        self,
        tenant_id: UUID,
        *,
        vacancy_id: UUID | None,
        state: CandidateState | None,
    ) -> Select[tuple[Candidate]]:
        query = select(Candidate).where(Candidate.tenant_id == tenant_id)
        if vacancy_id is not None:
            query = query.where(Candidate.vacancy_id == vacancy_id)
        if state is not None:
            query = query.where(Candidate.state == state)
        return query

    async def list(
        self,
        tenant_id: UUID,
        *,
        vacancy_id: UUID | None,
        state: CandidateState | None,
        limit: int,
        offset: int,
    ) -> tuple[list[Candidate], int]:
        query = self._filtered(tenant_id, vacancy_id=vacancy_id, state=state)
        total = await self._session.scalar(select(func.count()).select_from(query.subquery()))
        result = await self._session.scalars(
            query.order_by(Candidate.created_at.desc()).limit(limit).offset(offset)
        )
        return list(result), total or 0

    def add_history(self, entry: CandidateStateHistory) -> None:
        self._session.add(entry)

    async def list_history(
        self, tenant_id: UUID, candidate_id: UUID
    ) -> builtins.list[CandidateStateHistory]:
        result = await self._session.scalars(
            select(CandidateStateHistory)
            .where(
                CandidateStateHistory.candidate_id == candidate_id,
                CandidateStateHistory.tenant_id == tenant_id,
            )
            .order_by(CandidateStateHistory.created_at.asc())
        )
        return list(result)

    async def add_note(self, note: CandidateNote) -> CandidateNote:
        self._session.add(note)
        await self._session.flush()
        await self._session.refresh(note)
        return note

    async def list_notes(
        self, tenant_id: UUID, candidate_id: UUID
    ) -> builtins.list[CandidateNote]:
        result = await self._session.scalars(
            select(CandidateNote)
            .where(
                CandidateNote.candidate_id == candidate_id,
                CandidateNote.tenant_id == tenant_id,
            )
            .order_by(CandidateNote.created_at.desc())
        )
        return list(result)
