from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, File, UploadFile

from app.core.ratelimit import rate_limit
from app.core.security.dependencies import CurrentTenantId, require_role
from app.core.security.keycloak import Role
from app.core.storage import StoragePort, get_proctoring_storage
from app.db.session import TenantScopedSession
from app.modules.candidate_portal.security import CurrentCandidate, PortalSession
from app.modules.proctoring.schemas import (
    EventRead,
    EvidenceUrlRead,
    ReportEventsRequest,
    SessionDetailRead,
    SessionRead,
    SessionStartResponse,
)
from app.modules.proctoring.service import ProctoringService

ProctoringStorageDep = Annotated[StoragePort, Depends(get_proctoring_storage)]

# ---------------------------------------------------------------------- #
# Portal del candidato (JWT propio del examen técnico)
# ---------------------------------------------------------------------- #

portal_router = APIRouter(
    prefix="/api/v1/candidate-portal/proctoring",
    tags=["proctoring"],
    # Mismo límite general del portal público; los eventos llegan en lote.
    dependencies=[Depends(rate_limit("portal", limit=120, window_seconds=60))],
)


def _portal_service(session: PortalSession) -> ProctoringService:
    return ProctoringService(session)


PortalServiceDep = Annotated[ProctoringService, Depends(_portal_service)]


@portal_router.post("/start", response_model=SessionStartResponse, status_code=201)
async def start_session(
    service: PortalServiceDep, auth: CurrentCandidate
) -> SessionStartResponse:
    """Inicia la supervisión del examen técnico pendiente del enlace."""
    return SessionStartResponse.model_validate(await service.start(auth))


@portal_router.post("/events", response_model=list[EventRead])
async def report_events(
    service: PortalServiceDep, auth: CurrentCandidate, data: ReportEventsRequest
) -> list[EventRead]:
    """El frontend reporta eventos; la severidad la asigna el backend."""
    events = await service.report_events(auth, data.events, data.details)
    return [EventRead.model_validate(e) for e in events]


@portal_router.post("/events/{event_id}/evidence", response_model=EventRead)
async def upload_evidence(
    service: PortalServiceDep,
    auth: CurrentCandidate,
    storage: ProctoringStorageDep,
    event_id: UUID,
    file: Annotated[UploadFile, File()],
) -> EventRead:
    """Adjunta una captura (PNG/JPEG, máx 2 MB) al evento reportado."""
    data = await file.read()
    event = await service.upload_evidence(
        auth,
        storage,
        event_id=event_id,
        content_type=file.content_type or "application/octet-stream",
        data=data,
    )
    return EventRead.model_validate(event)


# ---------------------------------------------------------------------- #
# Staff (tenant_admin / RH)
# ---------------------------------------------------------------------- #

router = APIRouter(
    prefix="/api/v1",
    tags=["proctoring"],
    dependencies=[Depends(require_role(Role.TENANT_ADMIN, Role.RH))],
)


def _service(session: TenantScopedSession) -> ProctoringService:
    return ProctoringService(session)


ServiceDep = Annotated[ProctoringService, Depends(_service)]


@router.get("/candidates/{candidate_id}/proctoring", response_model=list[SessionRead])
async def list_candidate_sessions(
    service: ServiceDep, tenant_id: CurrentTenantId, candidate_id: UUID
) -> list[SessionRead]:
    sessions = await service.list_by_candidate(tenant_id, candidate_id)
    return [SessionRead.model_validate(s) for s in sessions]


@router.get("/proctoring/sessions/{session_id}", response_model=SessionDetailRead)
async def get_session_detail(
    service: ServiceDep, tenant_id: CurrentTenantId, session_id: UUID
) -> SessionDetailRead:
    session_row, events, live_score = await service.session_detail(tenant_id, session_id)
    return SessionDetailRead(
        **SessionRead.model_validate(session_row).model_dump(),
        events=[EventRead.model_validate(e) for e in events],
        live_integrity_score=live_score,
    )


@router.get("/proctoring/events/{event_id}/evidence", response_model=EvidenceUrlRead)
async def get_evidence_url(
    service: ServiceDep,
    tenant_id: CurrentTenantId,
    storage: ProctoringStorageDep,
    event_id: UUID,
) -> EvidenceUrlRead:
    """URL presignada de 15 minutos a la evidencia en MinIO."""
    return EvidenceUrlRead(url=await service.evidence_url(tenant_id, event_id, storage))
