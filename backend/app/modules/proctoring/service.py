"""Proctoring del examen técnico en el portal del candidato.

El frontend reporta eventos (cambio de pestaña, rostro ausente…); el backend
asigna severidad y penalización. Índice de integridad = 100 - penalizaciones
(piso 0); se congela al completar la sesión (el envío del examen la cierra).
La evidencia (capturas) vive en el bucket `proctoring-evidence`.
"""
from __future__ import annotations

import builtins
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.storage import StoragePort
from app.core.uploads import validate_file_signature
from app.modules.candidate_portal.security import CandidateAuth
from app.modules.exams.models import ExamResultStatus
from app.modules.exams.repository import ExamResultRepository
from app.modules.proctoring.exceptions import (
    InvalidEvidenceError,
    ProctoringEventNotFoundError,
    ProctoringSessionExistsError,
    ProctoringSessionNotActiveError,
    ProctoringSessionNotFoundError,
)
from app.modules.proctoring.models import (
    ProctoringEvent,
    ProctoringEventType,
    ProctoringSession,
    ProctoringSessionStatus,
    ProctoringSeverity,
)
from app.modules.proctoring.repository import ProctoringRepository

logger = structlog.get_logger(__name__)

# Severidad por tipo de evento (el cliente NO la manda).
EVENT_SEVERITY: dict[ProctoringEventType, ProctoringSeverity] = {
    ProctoringEventType.TAB_SWITCH: ProctoringSeverity.MEDIUM,
    ProctoringEventType.WINDOW_BLUR: ProctoringSeverity.LOW,
    ProctoringEventType.FULLSCREEN_EXIT: ProctoringSeverity.MEDIUM,
    ProctoringEventType.FACE_MISSING: ProctoringSeverity.HIGH,
    ProctoringEventType.MULTIPLE_FACES: ProctoringSeverity.HIGH,
    ProctoringEventType.FORBIDDEN_DEVICE: ProctoringSeverity.HIGH,
    ProctoringEventType.PASTE: ProctoringSeverity.MEDIUM,
    ProctoringEventType.OTHER: ProctoringSeverity.LOW,
}

# Penalización al índice de integridad por severidad.
SEVERITY_PENALTY: dict[ProctoringSeverity, float] = {
    ProctoringSeverity.LOW: 2.0,
    ProctoringSeverity.MEDIUM: 5.0,
    ProctoringSeverity.HIGH: 12.0,
}

EVIDENCE_CONTENT_TYPES = ("image/png", "image/jpeg")
MAX_EVIDENCE_BYTES = 2 * 1024 * 1024  # 2 MB


def compute_integrity(events: builtins.list[ProctoringEvent]) -> float:
    penalty = sum(SEVERITY_PENALTY[event.severity] for event in events)
    return max(0.0, round(100.0 - penalty, 2))


async def close_session_for_result(
    session: AsyncSession, tenant_id: UUID, exam_result_id: UUID
) -> None:
    """Cierre automático al enviar el examen (lo llama el portal): congela
    el índice de integridad de la sesión activa, si la hay."""
    repo = ProctoringRepository(session)
    session_row = await repo.get_active_for_result(tenant_id, exam_result_id)
    if session_row is None:
        return
    events = await repo.list_events(tenant_id, session_row.id)
    session_row.status = ProctoringSessionStatus.COMPLETED
    session_row.ended_at = datetime.now(UTC)
    session_row.integrity_score = Decimal(str(compute_integrity(events)))
    await repo.flush()
    logger.info(
        "proctoring_session_completed",
        session_id=str(session_row.id),
        integrity_score=str(session_row.integrity_score),
        events=len(events),
    )


class ProctoringService:
    def __init__(self, session: AsyncSession) -> None:
        self._repo = ProctoringRepository(session)
        self._exam_results = ExamResultRepository(session)

    # ------------------------------------------------------------------ #
    # Portal del candidato (JWT propio, purpose technical_exam)
    # ------------------------------------------------------------------ #

    async def _pending_result_id(self, auth: CandidateAuth) -> UUID:
        if auth.resource_id is None:
            raise ProctoringSessionNotFoundError()
        result = await self._exam_results.get(auth.tenant_id, auth.resource_id)
        if result is None:
            raise ProctoringSessionNotFoundError()
        if result.status != ExamResultStatus.PENDING:
            raise ProctoringSessionNotActiveError(result.status.value)
        return result.id

    async def start(self, auth: CandidateAuth) -> ProctoringSession:
        result_id = await self._pending_result_id(auth)
        if await self._repo.get_active_for_result(auth.tenant_id, result_id) is not None:
            raise ProctoringSessionExistsError()
        session_row = await self._repo.add_session(
            ProctoringSession(
                tenant_id=auth.tenant_id,
                candidate_id=auth.candidate_id,
                exam_result_id=result_id,
            )
        )
        logger.info(
            "proctoring_session_started",
            session_id=str(session_row.id),
            exam_result_id=str(result_id),
        )
        return session_row

    async def _active_session(self, auth: CandidateAuth) -> ProctoringSession:
        result_id = await self._pending_result_id(auth)
        session_row = await self._repo.get_active_for_result(auth.tenant_id, result_id)
        if session_row is None:
            raise ProctoringSessionNotFoundError()
        return session_row

    async def report_events(
        self,
        auth: CandidateAuth,
        event_types: builtins.list[ProctoringEventType],
        details: dict[str, Any] | None,
    ) -> builtins.list[ProctoringEvent]:
        session_row = await self._active_session(auth)
        now = datetime.now(UTC)
        events = [
            ProctoringEvent(
                tenant_id=auth.tenant_id,
                session_id=session_row.id,
                event_type=event_type,
                severity=EVENT_SEVERITY[event_type],
                occurred_at=now,
                details=details,
            )
            for event_type in event_types
        ]
        self._repo.add_events(events)
        await self._repo.flush()
        logger.info(
            "proctoring_events_reported",
            session_id=str(session_row.id),
            events=[e.event_type.value for e in events],
        )
        return events

    async def upload_evidence(
        self,
        auth: CandidateAuth,
        storage: StoragePort,
        *,
        event_id: UUID,
        content_type: str,
        data: bytes,
    ) -> ProctoringEvent:
        session_row = await self._active_session(auth)
        event = await self._repo.get_event(auth.tenant_id, event_id)
        if event is None or event.session_id != session_row.id:
            raise ProctoringEventNotFoundError()
        if content_type not in EVIDENCE_CONTENT_TYPES:
            raise InvalidEvidenceError(f"unsupported content type {content_type}")
        if len(data) > MAX_EVIDENCE_BYTES:
            raise InvalidEvidenceError("evidence exceeds 2 MB")
        validate_file_signature(content_type, data)
        extension = "png" if content_type == "image/png" else "jpg"
        key = f"{auth.tenant_id}/{session_row.id}/{uuid4()}.{extension}"
        await storage.put_object(key, data, content_type)
        event.evidence_object_key = key
        await self._repo.flush()
        return event

    # ------------------------------------------------------------------ #
    # Staff (tenant_admin / RH)
    # ------------------------------------------------------------------ #

    async def list_by_candidate(
        self, tenant_id: UUID, candidate_id: UUID
    ) -> builtins.list[ProctoringSession]:
        return await self._repo.list_sessions_by_candidate(tenant_id, candidate_id)

    async def session_detail(
        self, tenant_id: UUID, session_id: UUID
    ) -> tuple[ProctoringSession, builtins.list[ProctoringEvent], float]:
        session_row = await self._repo.get_session(tenant_id, session_id)
        if session_row is None:
            raise ProctoringSessionNotFoundError()
        events = await self._repo.list_events(tenant_id, session_id)
        return session_row, events, compute_integrity(events)

    async def evidence_url(
        self, tenant_id: UUID, event_id: UUID, storage: StoragePort
    ) -> str:
        event = await self._repo.get_event(tenant_id, event_id)
        if event is None or event.evidence_object_key is None:
            raise ProctoringEventNotFoundError()
        filename = event.evidence_object_key.rsplit("/", 1)[-1]
        return await storage.presigned_get_url(event.evidence_object_key, filename=filename)
