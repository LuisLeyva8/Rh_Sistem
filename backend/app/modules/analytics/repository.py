"""Consultas de agregación para dashboard y ranking.

El embudo y los tiempos por etapa salen de `candidate_state_history`
(append-only, por eso existe). SQL crudo con parámetros bindeados: son
agregaciones que el ORM solo estorbaría; corren bajo la sesión tenant-scoped
(RLS) y además filtran por tenant explícito, como todos los repos.
"""
from __future__ import annotations

import builtins
from typing import Any
from uuid import UUID

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.analytics.models import CandidateRankingSnapshot

_FUNNEL_SQL = text(
    """
    SELECT c.state::text AS state, COUNT(*) AS total
    FROM candidate c
    WHERE c.tenant_id = :tenant_id
      AND (CAST(:vacancy_id AS uuid) IS NULL OR c.vacancy_id = :vacancy_id)
    GROUP BY c.state
    """
)

# Duración en cada etapa: la entrada es la fila del historial (el registro
# del candidato ya escribe la fila inicial a 'new'); la salida, el evento
# siguiente del mismo candidato.
_STAGE_TIMES_SQL = text(
    """
    WITH events AS (
        SELECT h.candidate_id, h.to_state::text AS state, h.created_at
        FROM candidate_state_history h
        JOIN candidate c ON c.id = h.candidate_id
        WHERE h.tenant_id = :tenant_id
          AND (CAST(:vacancy_id AS uuid) IS NULL OR c.vacancy_id = :vacancy_id)
    ),
    spans AS (
        SELECT state, created_at,
               LEAD(created_at) OVER (PARTITION BY candidate_id ORDER BY created_at) AS next_at
        FROM events
    )
    SELECT state,
           AVG(EXTRACT(EPOCH FROM (next_at - created_at)) / 86400.0) AS avg_days,
           COUNT(*) AS samples
    FROM spans
    WHERE next_at IS NOT NULL
    GROUP BY state
    """
)

_OVERVIEW_SQL = text(
    """
    SELECT
      (SELECT COUNT(*) FROM vacancy v
        WHERE v.tenant_id = :tenant_id AND v.status = 'open') AS open_vacancies,
      (SELECT COUNT(*) FROM candidate c
        WHERE c.tenant_id = :tenant_id) AS total_candidates,
      (SELECT COUNT(*) FROM candidate c
        WHERE c.tenant_id = :tenant_id
          AND c.state NOT IN ('hired', 'rejected')) AS active_candidates,
      (SELECT COUNT(*) FROM candidate c
        WHERE c.tenant_id = :tenant_id AND c.state = 'hired') AS hired,
      (SELECT COUNT(*) FROM candidate c
        WHERE c.tenant_id = :tenant_id AND c.state = 'rejected') AS rejected,
      (SELECT AVG(EXTRACT(EPOCH FROM (h.created_at - c.created_at)) / 86400.0)
         FROM candidate_state_history h
         JOIN candidate c ON c.id = h.candidate_id
        WHERE h.tenant_id = :tenant_id AND h.to_state = 'hired') AS avg_days_to_hire
    """
)

# Componentes del ranking por candidato de la vacante (excluye rechazados).
_RANKING_SQL = text(
    """
    SELECT c.id AS candidate_id, c.full_name, c.state::text AS state,
      c.ai_match_score::float AS ai_match,
      (SELECT pr.score::float FROM psychometric_result pr
        WHERE pr.candidate_id = c.id AND pr.status = 'completed'
        ORDER BY pr.completed_at DESC LIMIT 1) AS psychometric,
      (SELECT er.score::float FROM exam_result er
        WHERE er.candidate_id = c.id AND er.status = 'graded'
        ORDER BY er.graded_at DESC LIMIT 1) AS technical_exam,
      (SELECT AVG(ie.overall_score)::float FROM interview_evaluation ie
        JOIN interview i ON i.id = ie.interview_id
        WHERE i.candidate_id = c.id) AS interview
    FROM candidate c
    WHERE c.tenant_id = :tenant_id AND c.vacancy_id = :vacancy_id
      AND c.state <> 'rejected'
    ORDER BY c.created_at ASC
    """
)


class AnalyticsRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def funnel(
        self, tenant_id: UUID, vacancy_id: UUID | None
    ) -> dict[str, int]:
        result = await self._session.execute(
            _FUNNEL_SQL, {"tenant_id": tenant_id, "vacancy_id": vacancy_id}
        )
        return {row.state: row.total for row in result}

    async def stage_times(
        self, tenant_id: UUID, vacancy_id: UUID | None
    ) -> builtins.list[dict[str, Any]]:
        result = await self._session.execute(
            _STAGE_TIMES_SQL, {"tenant_id": tenant_id, "vacancy_id": vacancy_id}
        )
        return [
            {"state": row.state, "avg_days": float(row.avg_days), "samples": row.samples}
            for row in result
        ]

    async def overview(self, tenant_id: UUID) -> dict[str, Any]:
        row = (await self._session.execute(_OVERVIEW_SQL, {"tenant_id": tenant_id})).one()
        return {
            "open_vacancies": row.open_vacancies,
            "total_candidates": row.total_candidates,
            "active_candidates": row.active_candidates,
            "hired": row.hired,
            "rejected": row.rejected,
            "avg_days_to_hire": (
                float(row.avg_days_to_hire) if row.avg_days_to_hire is not None else None
            ),
        }

    async def ranking_components(
        self, tenant_id: UUID, vacancy_id: UUID
    ) -> builtins.list[dict[str, Any]]:
        result = await self._session.execute(
            _RANKING_SQL, {"tenant_id": tenant_id, "vacancy_id": vacancy_id}
        )
        return [dict(row._mapping) for row in result]


class RankingSnapshotRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    def add_all(self, rows: builtins.list[CandidateRankingSnapshot]) -> None:
        self._session.add_all(rows)

    async def flush(self) -> None:
        await self._session.flush()

    async def latest_snapshot_id(self, tenant_id: UUID, vacancy_id: UUID) -> UUID | None:
        result = await self._session.execute(
            select(CandidateRankingSnapshot.snapshot_id)
            .where(
                CandidateRankingSnapshot.tenant_id == tenant_id,
                CandidateRankingSnapshot.vacancy_id == vacancy_id,
            )
            .order_by(CandidateRankingSnapshot.created_at.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def list_by_snapshot(
        self, tenant_id: UUID, snapshot_id: UUID
    ) -> builtins.list[CandidateRankingSnapshot]:
        result = await self._session.scalars(
            select(CandidateRankingSnapshot)
            .where(
                CandidateRankingSnapshot.snapshot_id == snapshot_id,
                CandidateRankingSnapshot.tenant_id == tenant_id,
            )
            .order_by(CandidateRankingSnapshot.position.asc())
        )
        return list(result)
