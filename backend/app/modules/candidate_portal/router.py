"""Endpoints públicos del portal del candidato: sin Keycloak. El canje del
enlace mágico emite un JWT propio corto; el resto exige ese bearer y
re-verifica el token en BD (revocable)."""
from typing import Annotated

from fastapi import APIRouter, Depends

from app.core.ratelimit import rate_limit
from app.db.session import PlatformSession
from app.modules.ai.queue import JobQueuePort, get_job_queue
from app.modules.candidate_portal.schemas import (
    ExchangeRequest,
    ExchangeResponse,
    PsychometricView,
    SubmitAnswersRequest,
    SubmitAnswersResponse,
    SubmitExamAnswersRequest,
    SubmitExamAnswersResponse,
    TechnicalExamView,
)
from app.modules.candidate_portal.security import CurrentCandidate, PortalSession
from app.modules.candidate_portal.service import PortalService

router = APIRouter(
    prefix="/api/v1/candidate-portal",
    tags=["candidate-portal"],
    # Endpoints públicos (sin Keycloak): límite general por IP.
    dependencies=[Depends(rate_limit("portal", limit=120, window_seconds=60))],
)


@router.post(
    "/exchange",
    response_model=ExchangeResponse,
    # El canje es el blanco de fuerza bruta de tokens: límite estricto.
    dependencies=[Depends(rate_limit("portal-exchange", limit=10, window_seconds=60))],
)
async def exchange_magic_link(
    # Sesión de plataforma: el enlace llega sin contexto de tenant; el
    # lookup es por hash y el resto del portal ya corre tenant-scoped.
    session: PlatformSession,
    data: ExchangeRequest,
) -> ExchangeResponse:
    return await PortalService(session).exchange(data.token)


def _service(
    session: PortalSession, queue: Annotated[JobQueuePort, Depends(get_job_queue)]
) -> PortalService:
    return PortalService(session, queue)


ServiceDep = Annotated[PortalService, Depends(_service)]


@router.get("/psychometric", response_model=PsychometricView)
async def get_psychometric(service: ServiceDep, auth: CurrentCandidate) -> PsychometricView:
    return await service.get_psychometric(auth)


@router.post("/psychometric/answers", response_model=SubmitAnswersResponse)
async def submit_psychometric_answers(
    service: ServiceDep, auth: CurrentCandidate, data: SubmitAnswersRequest
) -> SubmitAnswersResponse:
    return await service.submit_answers(auth, data)


@router.get("/technical-exam", response_model=TechnicalExamView)
async def get_technical_exam(service: ServiceDep, auth: CurrentCandidate) -> TechnicalExamView:
    return await service.get_technical_exam(auth)


@router.post("/technical-exam/answers", response_model=SubmitExamAnswersResponse)
async def submit_technical_exam_answers(
    service: ServiceDep, auth: CurrentCandidate, data: SubmitExamAnswersRequest
) -> SubmitExamAnswersResponse:
    """Recibe todas las respuestas del examen. Con preguntas abiertas la
    calificación IA corre en el worker; el candidato nunca ve su score."""
    return await service.submit_exam_answers(auth, data)
