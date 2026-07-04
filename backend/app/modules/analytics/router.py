from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends

from app.core.exceptions import NotFoundError
from app.core.security.dependencies import CurrentTenantId, require_role
from app.core.security.keycloak import Role
from app.db.session import TenantScopedSession
from app.modules.ai.queue import JobQueuePort, get_job_queue
from app.modules.analytics.repository import AnalyticsRepository
from app.modules.analytics.schemas import (
    FunnelRead,
    OverviewRead,
    RankingRead,
    RankingWeights,
    SnapshotEntryRead,
    SnapshotRead,
    StageTimeRead,
)
from app.modules.analytics.service import RankingService
from app.modules.users.dependencies import CurrentAppUser

router = APIRouter(
    prefix="/api/v1",
    tags=["analytics"],
    dependencies=[Depends(require_role(Role.TENANT_ADMIN, Role.RH))],
)

admin_only = Depends(require_role(Role.TENANT_ADMIN))


def _analytics(session: TenantScopedSession) -> AnalyticsRepository:
    return AnalyticsRepository(session)


def _ranking(session: TenantScopedSession) -> RankingService:
    return RankingService(session)


AnalyticsDep = Annotated[AnalyticsRepository, Depends(_analytics)]
RankingDep = Annotated[RankingService, Depends(_ranking)]


@router.get("/analytics/funnel", response_model=FunnelRead)
async def funnel(
    analytics: AnalyticsDep, tenant_id: CurrentTenantId, vacancy_id: UUID | None = None
) -> FunnelRead:
    """Candidatos por etapa actual (embudo), global o por vacante."""
    counts = await analytics.funnel(tenant_id, vacancy_id)
    return FunnelRead(counts=counts, total=sum(counts.values()))


@router.get("/analytics/stage-times", response_model=list[StageTimeRead])
async def stage_times(
    analytics: AnalyticsDep, tenant_id: CurrentTenantId, vacancy_id: UUID | None = None
) -> list[StageTimeRead]:
    """Días promedio en cada etapa (de `candidate_state_history`)."""
    rows = await analytics.stage_times(tenant_id, vacancy_id)
    return [StageTimeRead.model_validate(row) for row in rows]


@router.get("/analytics/overview", response_model=OverviewRead)
async def overview(analytics: AnalyticsDep, tenant_id: CurrentTenantId) -> OverviewRead:
    return OverviewRead.model_validate(await analytics.overview(tenant_id))


@router.get("/analytics/ranking-weights", response_model=RankingWeights)
async def get_ranking_weights(
    ranking: RankingDep, tenant_id: CurrentTenantId
) -> RankingWeights:
    return await ranking.get_weights(tenant_id)


@router.put(
    "/analytics/ranking-weights", response_model=RankingWeights, dependencies=[admin_only]
)
async def update_ranking_weights(
    ranking: RankingDep, tenant_id: CurrentTenantId, data: RankingWeights
) -> RankingWeights:
    """Pesos por componente (persisten en `tenant.settings.ranking_weights`)."""
    return await ranking.update_weights(tenant_id, data)


@router.get("/vacancies/{vacancy_id}/ranking", response_model=RankingRead)
async def vacancy_ranking(
    ranking: RankingDep, tenant_id: CurrentTenantId, vacancy_id: UUID
) -> RankingRead:
    """Ranking ponderado calculado al vuelo con los pesos vigentes."""
    entries, weights = await ranking.ranking(tenant_id, vacancy_id)
    return RankingRead(vacancy_id=vacancy_id, weights=weights, entries=entries)


@router.post(
    "/vacancies/{vacancy_id}/ranking/snapshot", response_model=SnapshotRead, status_code=202
)
async def create_ranking_snapshot(
    ranking: RankingDep,
    tenant_id: CurrentTenantId,
    actor: CurrentAppUser,
    vacancy_id: UUID,
    queue: Annotated[JobQueuePort, Depends(get_job_queue)],
) -> SnapshotRead:
    """Congela el ranking actual; la explicación IA la agrega el worker."""
    snapshot_id, rows = await ranking.create_snapshot(tenant_id, actor, vacancy_id, queue)
    if not rows:
        raise NotFoundError("The vacancy has no rankable candidates")
    weights = await ranking.get_weights(tenant_id)
    return SnapshotRead(
        snapshot_id=snapshot_id,
        vacancy_id=vacancy_id,
        created_at=rows[0].created_at,
        weights=weights,
        entries=[SnapshotEntryRead.model_validate(row) for row in rows],
    )


@router.get("/vacancies/{vacancy_id}/ranking/snapshot", response_model=SnapshotRead)
async def latest_ranking_snapshot(
    ranking: RankingDep, tenant_id: CurrentTenantId, vacancy_id: UUID
) -> SnapshotRead:
    """Último snapshot persistido (con explicación IA si ya corrió)."""
    rows = await ranking.latest_snapshot(tenant_id, vacancy_id)
    if not rows:
        raise NotFoundError("No ranking snapshot exists for this vacancy")
    return SnapshotRead(
        snapshot_id=rows[0].snapshot_id,
        vacancy_id=vacancy_id,
        created_at=rows[0].created_at,
        weights=RankingWeights.model_validate(rows[0].weights),
        entries=[SnapshotEntryRead.model_validate(row) for row in rows],
    )
