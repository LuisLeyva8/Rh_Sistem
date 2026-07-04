"""Dashboard, ranking ponderado y snapshots con explicación IA.

El total de un candidato renormaliza los pesos sobre los componentes que YA
tiene evaluados (un candidato sin examen no queda castigado por un 0
inexistente); sin ningún componente, el total es None y va al final. La
explicación IA de un snapshot la genera el worker en UNA llamada por corrida.
"""
from __future__ import annotations

import builtins
import json
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.ai.llm import LLMPort, LLMUnavailableError
from app.modules.ai.models import AiOperation, TenantUsageMetric
from app.modules.ai.prompts import RANKING_EXPLANATION_PROMPT, render_prompt
from app.modules.ai.queue import JobQueuePort
from app.modules.ai.repository import UsageMetricRepository
from app.modules.analytics.models import CandidateRankingSnapshot
from app.modules.analytics.repository import AnalyticsRepository, RankingSnapshotRepository
from app.modules.analytics.schemas import RankingEntry, RankingWeights
from app.modules.tenants.repository import TenantRepository
from app.modules.users.models import AppUser
from app.modules.vacancies.exceptions import VacancyNotFoundError
from app.modules.vacancies.repository import VacancyRepository

logger = structlog.get_logger(__name__)

_COMPONENTS = ("ai_match", "psychometric", "technical_exam", "interview")

RANKING_EXPLANATION_SYSTEM = (
    "Eres un analista de reclutamiento. Explicas de forma breve y factual "
    "por qué cada candidato ocupa su posición en el ranking, citando sus "
    "componentes. La decisión siempre es del equipo de RH. Respondes solo "
    "con el JSON pedido."
)

RANKING_EXPLANATION_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "explanations": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "position": {"type": "integer"},
                    "explanation": {"type": "string"},
                },
                "required": ["position", "explanation"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["explanations"],
    "additionalProperties": False,
}


def compute_entries(
    rows: builtins.list[dict[str, Any]], weights: RankingWeights
) -> builtins.list[RankingEntry]:
    """Ordena por total desc (sin componentes al final, por antigüedad)."""
    weight_map = weights.model_dump()
    scored: builtins.list[tuple[float | None, dict[str, Any], dict[str, float | None]]] = []
    for row in rows:
        components: dict[str, float | None] = {key: row.get(key) for key in _COMPONENTS}
        weighted = [
            (weight_map[key], value)
            for key, value in components.items()
            if value is not None and weight_map[key] > 0
        ]
        total_weight = sum(weight for weight, _ in weighted)
        total = (
            round(sum(weight * value for weight, value in weighted) / total_weight, 2)
            if total_weight > 0
            else None
        )
        scored.append((total, row, components))

    scored.sort(key=lambda item: (item[0] is None, -(item[0] or 0)))
    return [
        RankingEntry(
            candidate_id=row["candidate_id"],
            full_name=row["full_name"],
            state=row["state"],
            position=index + 1,
            total_score=total,
            components=components,
        )
        for index, (total, row, components) in enumerate(scored)
    ]


class RankingService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._analytics = AnalyticsRepository(session)
        self._snapshots = RankingSnapshotRepository(session)
        self._tenants = TenantRepository(session)
        self._vacancies = VacancyRepository(session)

    async def get_weights(self, tenant_id: UUID) -> RankingWeights:
        tenant = await self._tenants.get(tenant_id)
        raw = (tenant.settings or {}).get("ranking_weights") if tenant else None
        if not isinstance(raw, dict):
            return RankingWeights()
        return RankingWeights.model_validate(raw)

    async def update_weights(self, tenant_id: UUID, weights: RankingWeights) -> RankingWeights:
        tenant = await self._tenants.get(tenant_id)
        assert tenant is not None  # la sesión tenant-scoped garantiza la fila
        # Reasignación completa: JSONB no trackea mutaciones in-place.
        tenant.settings = {**(tenant.settings or {}), "ranking_weights": weights.model_dump()}
        await self._session.flush()
        logger.info("ranking_weights_updated", tenant_id=str(tenant_id))
        return weights

    async def _ranked_entries(
        self, tenant_id: UUID, vacancy_id: UUID
    ) -> tuple[builtins.list[RankingEntry], RankingWeights]:
        if await self._vacancies.get(tenant_id, vacancy_id) is None:
            raise VacancyNotFoundError()
        weights = await self.get_weights(tenant_id)
        rows = await self._analytics.ranking_components(tenant_id, vacancy_id)
        return compute_entries(rows, weights), weights

    async def ranking(
        self, tenant_id: UUID, vacancy_id: UUID
    ) -> tuple[builtins.list[RankingEntry], RankingWeights]:
        return await self._ranked_entries(tenant_id, vacancy_id)

    async def create_snapshot(
        self, tenant_id: UUID, actor: AppUser, vacancy_id: UUID, queue: JobQueuePort
    ) -> tuple[UUID, builtins.list[CandidateRankingSnapshot]]:
        """Persiste la corrida y encola la explicación IA (una llamada)."""
        entries, weights = await self._ranked_entries(tenant_id, vacancy_id)
        snapshot_id = uuid4()
        rows = [
            CandidateRankingSnapshot(
                snapshot_id=snapshot_id,
                tenant_id=tenant_id,
                vacancy_id=vacancy_id,
                candidate_id=entry.candidate_id,
                created_by=actor.id,
                position=entry.position,
                total_score=(
                    Decimal(str(entry.total_score)) if entry.total_score is not None else None
                ),
                components=entry.components,
                weights=weights.model_dump(),
            )
            for entry in entries
        ]
        self._snapshots.add_all(rows)
        await self._snapshots.flush()
        if rows:
            await queue.enqueue(
                "explain_ranking", tenant_id=str(tenant_id), snapshot_id=str(snapshot_id)
            )
        logger.info(
            "ranking_snapshot_created",
            snapshot_id=str(snapshot_id),
            vacancy_id=str(vacancy_id),
            candidates=len(rows),
        )
        return snapshot_id, rows

    async def latest_snapshot(
        self, tenant_id: UUID, vacancy_id: UUID
    ) -> builtins.list[CandidateRankingSnapshot]:
        if await self._vacancies.get(tenant_id, vacancy_id) is None:
            raise VacancyNotFoundError()
        snapshot_id = await self._snapshots.latest_snapshot_id(tenant_id, vacancy_id)
        if snapshot_id is None:
            return []
        return await self._snapshots.list_by_snapshot(tenant_id, snapshot_id)


async def run_ranking_explanation(
    session: AsyncSession, llm: LLMPort, *, tenant_id: UUID, snapshot_id: UUID
) -> bool:
    """Genera la explicación IA de un snapshot (corre en el worker)."""
    snapshots = RankingSnapshotRepository(session)
    rows = await snapshots.list_by_snapshot(tenant_id, snapshot_id)
    if not rows:
        logger.warning("ranking_explanation_missing", snapshot_id=str(snapshot_id))
        return False
    vacancy = await VacancyRepository(session).get(tenant_id, rows[0].vacancy_id)
    if vacancy is None:
        return False

    candidates_block = json.dumps(
        [
            {
                "position": row.position,
                "total_score": float(row.total_score) if row.total_score is not None else None,
                "components": row.components,
            }
            for row in rows
        ],
        ensure_ascii=False,
        indent=2,
    )
    result = await llm.generate_structured(
        system=RANKING_EXPLANATION_SYSTEM,
        user_text=render_prompt(
            RANKING_EXPLANATION_PROMPT,
            title=vacancy.title,
            seniority=vacancy.seniority.value,
            weights=json.dumps(rows[0].weights, ensure_ascii=False),
            candidates_block=candidates_block,
        ),
        schema=RANKING_EXPLANATION_SCHEMA,
    )
    explanations = {int(e["position"]): str(e["explanation"]) for e in result.data["explanations"]}
    missing = [row.position for row in rows if row.position not in explanations]
    if missing:
        raise LLMUnavailableError(f"ranking explanation missing positions {missing}")
    for row in rows:
        row.ai_explanation = explanations[row.position]

    usage = UsageMetricRepository(session)
    usage.add(
        TenantUsageMetric(
            tenant_id=tenant_id,
            operation=AiOperation.RANKING_EXPLANATION,
            model=result.model,
            prompt_version=RANKING_EXPLANATION_PROMPT,
            input_tokens=result.input_tokens,
            output_tokens=result.output_tokens,
            resource_id=snapshot_id,
        )
    )
    await usage.flush()
    logger.info(
        "ranking_explanation_completed", snapshot_id=str(snapshot_id), rows=len(rows)
    )
    return True
