from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends

from app.core.security.dependencies import CurrentTenantId, require_role
from app.core.security.keycloak import Role
from app.db.session import TenantScopedSession
from app.modules.ai.queue import JobQueuePort, get_job_queue
from app.modules.ai.repository import UsageMetricRepository
from app.modules.ai.schemas import AnalysisQueuedResponse, UsageSummaryRead
from app.modules.ai.service import find_latest_cv_key
from app.modules.candidates.exceptions import CandidateNotFoundError
from app.modules.candidates.repository import CandidateRepository
from app.modules.documents.exceptions import DocumentNotFoundError

router = APIRouter(
    prefix="/api/v1",
    tags=["ai"],
    dependencies=[Depends(require_role(Role.TENANT_ADMIN, Role.RH))],
)

QueueDep = Annotated[JobQueuePort, Depends(get_job_queue)]


@router.post(
    "/candidates/{candidate_id}/ai-analysis",
    response_model=AnalysisQueuedResponse,
    status_code=202,
)
async def trigger_cv_analysis(
    session: TenantScopedSession,
    queue: QueueDep,
    tenant_id: CurrentTenantId,
    candidate_id: UUID,
) -> AnalysisQueuedResponse:
    """(Re)encola el análisis IA del CV. También se encola solo al subir un
    CV y al activarse el bloque `ai_analysis` del workflow."""
    if await CandidateRepository(session).get(tenant_id, candidate_id) is None:
        raise CandidateNotFoundError()
    if await find_latest_cv_key(session, tenant_id, candidate_id) is None:
        raise DocumentNotFoundError()
    await queue.enqueue(
        "analyze_candidate_cv", tenant_id=str(tenant_id), candidate_id=str(candidate_id)
    )
    return AnalysisQueuedResponse(detail="Análisis de CV encolado")


@router.get(
    "/ai/usage",
    response_model=list[UsageSummaryRead],
    dependencies=[Depends(require_role(Role.TENANT_ADMIN))],
)
async def ai_usage_summary(
    session: TenantScopedSession, tenant_id: CurrentTenantId
) -> list[UsageSummaryRead]:
    """Consumo de IA del tenant, agregado por operación."""
    rows = await UsageMetricRepository(session).summary(tenant_id)
    return [UsageSummaryRead.model_validate(row) for row in rows]
