from datetime import datetime
from typing import Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

# Componentes del ranking y sus pesos por defecto (40/30/20/10 del spec).
DEFAULT_RANKING_WEIGHTS: dict[str, float] = {
    "ai_match": 40,
    "psychometric": 30,
    "technical_exam": 20,
    "interview": 10,
}


class RankingWeights(BaseModel):
    """Pesos por componente (0-100). No exigen sumar 100: el total se
    calcula renormalizando sobre los componentes que el candidato ya tiene
    evaluados."""

    model_config = ConfigDict(extra="forbid")

    ai_match: float = Field(default=40, ge=0, le=100)
    psychometric: float = Field(default=30, ge=0, le=100)
    technical_exam: float = Field(default=20, ge=0, le=100)
    interview: float = Field(default=10, ge=0, le=100)

    @model_validator(mode="after")
    def at_least_one_positive(self) -> Self:
        if all(v == 0 for v in self.model_dump().values()):
            raise ValueError("at least one weight must be positive")
        return self


class FunnelRead(BaseModel):
    # estado → candidatos actualmente en él.
    counts: dict[str, int]
    total: int


class StageTimeRead(BaseModel):
    state: str
    avg_days: float
    samples: int


class OverviewRead(BaseModel):
    open_vacancies: int
    total_candidates: int
    active_candidates: int
    hired: int
    rejected: int
    avg_days_to_hire: float | None


class RankingEntry(BaseModel):
    candidate_id: UUID
    full_name: str
    state: str
    position: int
    # None = sin ningún componente evaluado todavía.
    total_score: float | None
    components: dict[str, float | None]


class RankingRead(BaseModel):
    vacancy_id: UUID
    weights: RankingWeights
    entries: list[RankingEntry]


class SnapshotEntryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    candidate_id: UUID
    position: int
    total_score: float | None
    components: dict[str, float | None]
    ai_explanation: str | None


class SnapshotRead(BaseModel):
    snapshot_id: UUID
    vacancy_id: UUID
    created_at: datetime
    weights: RankingWeights
    entries: list[SnapshotEntryRead]
