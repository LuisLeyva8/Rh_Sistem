from __future__ import annotations

import builtins
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.proctoring.models import (
    ProctoringEvent,
    ProctoringSession,
    ProctoringSessionStatus,
    ProctoringVideoSegment,
)


class ProctoringRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add_session(self, session_row: ProctoringSession) -> ProctoringSession:
        self._session.add(session_row)
        await self._session.flush()
        await self._session.refresh(session_row)
        return session_row

    async def flush(self) -> None:
        await self._session.flush()

    async def get_session(
        self, tenant_id: UUID, session_id: UUID
    ) -> ProctoringSession | None:
        result = await self._session.scalars(
            select(ProctoringSession).where(
                ProctoringSession.id == session_id,
                ProctoringSession.tenant_id == tenant_id,
            )
        )
        return result.first()

    async def get_active_for_subject(
        self,
        tenant_id: UUID,
        *,
        exam_result_id: UUID | None = None,
        psychometric_result_id: UUID | None = None,
    ) -> ProctoringSession | None:
        if exam_result_id is not None:
            subject_clause = ProctoringSession.exam_result_id == exam_result_id
        else:
            subject_clause = ProctoringSession.psychometric_result_id == psychometric_result_id
        result = await self._session.scalars(
            select(ProctoringSession).where(
                subject_clause,
                ProctoringSession.tenant_id == tenant_id,
                ProctoringSession.status == ProctoringSessionStatus.ACTIVE,
            )
        )
        return result.first()

    async def list_sessions_by_candidate(
        self, tenant_id: UUID, candidate_id: UUID
    ) -> builtins.list[ProctoringSession]:
        result = await self._session.scalars(
            select(ProctoringSession)
            .where(
                ProctoringSession.candidate_id == candidate_id,
                ProctoringSession.tenant_id == tenant_id,
            )
            .order_by(ProctoringSession.started_at.desc())
        )
        return list(result)

    def add_events(self, events: builtins.list[ProctoringEvent]) -> None:
        self._session.add_all(events)

    async def list_events(
        self, tenant_id: UUID, session_id: UUID
    ) -> builtins.list[ProctoringEvent]:
        result = await self._session.scalars(
            select(ProctoringEvent)
            .where(
                ProctoringEvent.session_id == session_id,
                ProctoringEvent.tenant_id == tenant_id,
            )
            .order_by(ProctoringEvent.occurred_at.asc())
        )
        return list(result)

    async def get_event(
        self, tenant_id: UUID, event_id: UUID
    ) -> ProctoringEvent | None:
        result = await self._session.scalars(
            select(ProctoringEvent).where(
                ProctoringEvent.id == event_id, ProctoringEvent.tenant_id == tenant_id
            )
        )
        return result.first()

    async def add_video_segment(
        self, segment: ProctoringVideoSegment
    ) -> ProctoringVideoSegment:
        self._session.add(segment)
        await self._session.flush()
        return segment

    async def list_recording_ids(self, session_id: UUID) -> builtins.list[UUID]:
        result = await self._session.scalars(
            select(ProctoringVideoSegment.recording_id)
            .where(ProctoringVideoSegment.session_id == session_id)
            .distinct()
        )
        return list(result)

    async def list_segments(
        self, session_id: UUID, recording_id: UUID
    ) -> builtins.list[ProctoringVideoSegment]:
        result = await self._session.scalars(
            select(ProctoringVideoSegment)
            .where(
                ProctoringVideoSegment.session_id == session_id,
                ProctoringVideoSegment.recording_id == recording_id,
            )
            .order_by(ProctoringVideoSegment.sequence_number.asc())
        )
        return list(result)
