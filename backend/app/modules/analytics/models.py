from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, Index, Integer, Numeric, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class CandidateRankingSnapshot(Base):
    """Foto del ranking ponderado de una vacante en un momento dado.

    Una corrida = varias filas (una por candidato) que comparten
    `snapshot_id`; congela pesos y componentes usados. `ai_explanation` la
    llena el worker después (una sola llamada al LLM por corrida)."""

    __tablename__ = "candidate_ranking_snapshot"
    __table_args__ = (
        Index(
            "ix_ranking_snapshot_tenant_vacancy_snapshot",
            "tenant_id",
            "vacancy_id",
            "snapshot_id",
        ),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    # Agrupa las filas de una misma corrida.
    snapshot_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), index=True)
    tenant_id: Mapped[UUID] = mapped_column(ForeignKey("tenant.id", ondelete="RESTRICT"))
    vacancy_id: Mapped[UUID] = mapped_column(ForeignKey("vacancy.id", ondelete="CASCADE"))
    candidate_id: Mapped[UUID] = mapped_column(ForeignKey("candidate.id", ondelete="CASCADE"))
    created_by: Mapped[UUID | None] = mapped_column(
        ForeignKey("app_user.id", ondelete="SET NULL")
    )

    # 1 = mejor. Los candidatos sin ningún componente van al final.
    position: Mapped[int] = mapped_column(Integer)
    # None si el candidato no tiene ningún componente evaluado aún.
    total_score: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    # {componente: score 0-100 | null} y {componente: peso} usados.
    components: Mapped[dict[str, Any]] = mapped_column(JSONB)
    weights: Mapped[dict[str, Any]] = mapped_column(JSONB)
    ai_explanation: Mapped[str | None] = mapped_column(Text)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
