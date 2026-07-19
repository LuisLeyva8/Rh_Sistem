"""Proctoring del examen técnico y de la prueba psicométrica en el portal
del candidato.

El frontend reporta eventos (cambio de pestaña, rostro ausente…) y sube
video/audio en vivo; el backend asigna severidad y penalización — el
cliente nunca decide esas cosas. Índice de integridad = 100 - penalizaciones
(piso 0); se congela al completar la sesión (el envío del examen/prueba la
cierra). La evidencia (capturas, video) vive en el bucket
`proctoring-evidence` (el video bajo el prefijo `video/`).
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
from app.modules.ai.queue import JobQueuePort
from app.modules.candidate_portal.models import TokenPurpose
from app.modules.candidate_portal.security import CandidateAuth
from app.modules.exams.models import ExamResultStatus
from app.modules.exams.repository import ExamResultRepository
from app.modules.proctoring.exceptions import (
    InvalidEvidenceError,
    InvalidVideoSegmentError,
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
    ProctoringVideoSegment,
    ProctoringVideoStatus,
)
from app.modules.proctoring.repository import ProctoringRepository
from app.modules.psychometrics.models import ResultStatus
from app.modules.psychometrics.repository import PsychometricResultRepository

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
    # Heurística por energía de audio (VAD), no diferenciación real de
    # voces: severidad media, igual de "no confiable" que el resto de
    # señales que manda el cliente.
    ProctoringEventType.VOICE_DETECTED: ProctoringSeverity.MEDIUM,
    ProctoringEventType.CAMERA_LOST: ProctoringSeverity.HIGH,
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

VIDEO_CONTENT_TYPE_PREFIXES = ("video/webm", "video/mp4")
MAX_VIDEO_CHUNK_BYTES = 8 * 1024 * 1024  # 8 MB


def compute_integrity(events: builtins.list[ProctoringEvent]) -> float:
    penalty = sum(SEVERITY_PENALTY[event.severity] for event in events)
    return max(0.0, round(100.0 - penalty, 2))


async def _close_session(
    session: AsyncSession,
    tenant_id: UUID,
    session_row: ProctoringSession,
    queue: JobQueuePort | None,
) -> None:
    repo = ProctoringRepository(session)
    events = await repo.list_events(tenant_id, session_row.id)
    session_row.status = ProctoringSessionStatus.COMPLETED
    session_row.ended_at = datetime.now(UTC)
    session_row.integrity_score = Decimal(str(compute_integrity(events)))
    if session_row.video_status != ProctoringVideoStatus.NOT_RECORDED:
        session_row.video_status = ProctoringVideoStatus.CONSOLIDATING
        if queue is not None:
            await queue.enqueue(
                "consolidate_proctoring_video",
                tenant_id=str(tenant_id),
                session_id=str(session_row.id),
            )
    await repo.flush()
    logger.info(
        "proctoring_session_completed",
        session_id=str(session_row.id),
        integrity_score=str(session_row.integrity_score),
        events=len(events),
    )


async def close_session_for_result(
    session: AsyncSession,
    tenant_id: UUID,
    exam_result_id: UUID,
    queue: JobQueuePort | None = None,
) -> None:
    """Cierre automático al enviar el examen técnico (lo llama el portal):
    congela el índice de integridad de la sesión activa, si la hay, y
    encola la consolidación del video si se grabó alguno."""
    repo = ProctoringRepository(session)
    session_row = await repo.get_active_for_subject(tenant_id, exam_result_id=exam_result_id)
    if session_row is None:
        return
    await _close_session(session, tenant_id, session_row, queue)


async def close_session_for_psychometric_result(
    session: AsyncSession,
    tenant_id: UUID,
    psychometric_result_id: UUID,
    queue: JobQueuePort | None = None,
) -> None:
    """Espejo de `close_session_for_result` para la prueba psicométrica."""
    repo = ProctoringRepository(session)
    session_row = await repo.get_active_for_subject(
        tenant_id, psychometric_result_id=psychometric_result_id
    )
    if session_row is None:
        return
    await _close_session(session, tenant_id, session_row, queue)


class ProctoringService:
    def __init__(self, session: AsyncSession, queue: JobQueuePort | None = None) -> None:
        self._repo = ProctoringRepository(session)
        self._exam_results = ExamResultRepository(session)
        self._psychometric_results = PsychometricResultRepository(session)
        self._queue = queue

    # ------------------------------------------------------------------ #
    # Portal del candidato (JWT propio, purpose technical_exam o
    # psychometric_test)
    # ------------------------------------------------------------------ #

    async def _pending_subject(self, auth: CandidateAuth) -> tuple[UUID | None, UUID | None]:
        """(exam_result_id, psychometric_result_id) del recurso pendiente al
        que apunta el JWT — exactamente uno de los dos no-nulo."""
        if auth.resource_id is None:
            raise ProctoringSessionNotFoundError()
        if auth.purpose == TokenPurpose.TECHNICAL_EXAM:
            exam_result = await self._exam_results.get(auth.tenant_id, auth.resource_id)
            if exam_result is None:
                raise ProctoringSessionNotFoundError()
            if exam_result.status != ExamResultStatus.PENDING:
                raise ProctoringSessionNotActiveError(exam_result.status.value)
            return exam_result.id, None
        if auth.purpose == TokenPurpose.PSYCHOMETRIC_TEST:
            psych_result = await self._psychometric_results.get(auth.tenant_id, auth.resource_id)
            if psych_result is None:
                raise ProctoringSessionNotFoundError()
            if psych_result.status != ResultStatus.PENDING:
                raise ProctoringSessionNotActiveError(psych_result.status.value)
            return None, psych_result.id
        raise ProctoringSessionNotFoundError()

    async def start(self, auth: CandidateAuth) -> ProctoringSession:
        exam_result_id, psychometric_result_id = await self._pending_subject(auth)
        existing = await self._repo.get_active_for_subject(
            auth.tenant_id,
            exam_result_id=exam_result_id,
            psychometric_result_id=psychometric_result_id,
        )
        if existing is not None:
            raise ProctoringSessionExistsError()
        session_row = await self._repo.add_session(
            ProctoringSession(
                tenant_id=auth.tenant_id,
                candidate_id=auth.candidate_id,
                exam_result_id=exam_result_id,
                psychometric_result_id=psychometric_result_id,
            )
        )
        logger.info(
            "proctoring_session_started",
            session_id=str(session_row.id),
            exam_result_id=str(exam_result_id) if exam_result_id else None,
            psychometric_result_id=(
                str(psychometric_result_id) if psychometric_result_id else None
            ),
        )
        return session_row

    async def _active_session(self, auth: CandidateAuth) -> ProctoringSession:
        exam_result_id, psychometric_result_id = await self._pending_subject(auth)
        session_row = await self._repo.get_active_for_subject(
            auth.tenant_id,
            exam_result_id=exam_result_id,
            psychometric_result_id=psychometric_result_id,
        )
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
        if event.event_type == ProctoringEventType.MULTIPLE_FACES and self._queue is not None:
            # El cliente no es confiable: se le pide una segunda opinión a
            # un modelo de visión sobre la misma captura (corre en el
            # worker, no bloquea la subida).
            await self._queue.enqueue(
                "verify_face_evidence", tenant_id=str(auth.tenant_id), event_id=str(event.id)
            )
        return event

    async def upload_video_segment(
        self,
        auth: CandidateAuth,
        storage: StoragePort,
        *,
        recording_id: UUID,
        sequence_number: int,
        content_type: str,
        data: bytes,
    ) -> None:
        """Un pedazo (timeslice) de la grabación continua del candidato.
        Se sube apenas se produce en el navegador — si la pestaña se cierra
        a medio examen, lo ya subido no se pierde."""
        session_row = await self._active_session(auth)
        # `MediaRecorder.mimeType` siempre trae parámetros de codec (ej.
        # "video/webm;codecs=vp9,opus") — comparar solo el tipo base.
        base_content_type = content_type.split(";", 1)[0].strip()
        if not base_content_type.startswith(VIDEO_CONTENT_TYPE_PREFIXES):
            raise InvalidVideoSegmentError(f"unsupported content type {content_type}")
        if len(data) > MAX_VIDEO_CHUNK_BYTES:
            raise InvalidVideoSegmentError("video chunk exceeds 8 MB")
        key = (
            f"{auth.tenant_id}/{session_row.id}/video/{recording_id}/"
            f"{sequence_number:06d}.webm"
        )
        await storage.put_object(key, data, content_type)
        await self._repo.add_video_segment(
            ProctoringVideoSegment(
                tenant_id=auth.tenant_id,
                session_id=session_row.id,
                recording_id=recording_id,
                sequence_number=sequence_number,
                object_key=key,
                content_type=content_type,
                size_bytes=len(data),
            )
        )
        if session_row.video_status == ProctoringVideoStatus.NOT_RECORDED:
            session_row.video_status = ProctoringVideoStatus.RECORDING
        await self._repo.flush()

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

    async def video_urls(
        self, tenant_id: UUID, session_id: UUID, storage: StoragePort
    ) -> builtins.list[dict[str, Any]]:
        session_row = await self._repo.get_session(tenant_id, session_id)
        if session_row is None:
            raise ProctoringSessionNotFoundError()
        entries = session_row.consolidated_video_keys or []
        videos = []
        for entry in entries:
            object_key = entry["object_key"]
            filename = object_key.rsplit("/", 1)[-1]
            videos.append(
                {
                    "recording_id": entry["recording_id"],
                    "url": await storage.presigned_get_url(object_key, filename=filename),
                    "started_at": entry["started_at"],
                    "ended_at": entry["ended_at"],
                }
            )
        return videos


async def run_video_consolidation(
    session: AsyncSession, storage: StoragePort, *, tenant_id: UUID, session_id: UUID
) -> bool:
    """Concatena, por `recording_id`, los pedazos subidos en vivo
    (`ProctoringVideoSegment`) en un único .webm — son fragmentos de UNA
    sola grabación continua de MediaRecorder, así que concatenar los bytes
    en orden reconstruye un archivo válido (no requiere reencode). Lo
    corre el worker, encolado al cerrar la sesión."""
    repo = ProctoringRepository(session)
    session_row = await repo.get_session(tenant_id, session_id)
    if session_row is None:
        return False
    try:
        consolidated = list(session_row.consolidated_video_keys or [])
        already_done = {entry["recording_id"] for entry in consolidated}
        for recording_id in await repo.list_recording_ids(session_id):
            if str(recording_id) in already_done:
                continue
            segments = await repo.list_segments(session_id, recording_id)
            if not segments:
                continue
            data = b"".join([await storage.get_object(segment.object_key) for segment in segments])
            key = f"{tenant_id}/{session_id}/video/{recording_id}/consolidated.webm"
            await storage.put_object(key, data, "video/webm")
            # Aproximación del rango real de grabación a partir de cuándo se
            # subió cada pedazo — suficiente para ubicar el momento de un
            # evento dentro del video, no para precisión al frame.
            consolidated.append(
                {
                    "recording_id": str(recording_id),
                    "object_key": key,
                    "started_at": segments[0].created_at.isoformat(),
                    "ended_at": segments[-1].created_at.isoformat(),
                }
            )
        session_row.consolidated_video_keys = consolidated
        session_row.video_status = ProctoringVideoStatus.READY
        await repo.flush()
        logger.info(
            "proctoring_video_consolidated",
            session_id=str(session_id),
            recordings=len(consolidated),
        )
        return True
    except Exception:
        logger.exception("proctoring_video_consolidation_failed", session_id=str(session_id))
        session_row.video_status = ProctoringVideoStatus.FAILED
        await repo.flush()
        return False
