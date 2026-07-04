"""Tasks arq de IA. Cada job abre su transacción con el GUC del tenant
(mismas garantías RLS que un request) y resuelve sus dependencias por los
puertos (LLM, storage) — los tests llaman a los servicios directamente."""
from typing import Any
from uuid import UUID

import structlog
from sqlalchemy import text

from app.core.storage import get_storage
from app.db.session import get_sessionmaker
from app.modules.ai.llm import get_llm
from app.modules.ai.service import run_cv_analysis

logger = structlog.get_logger(__name__)


async def analyze_candidate_cv(ctx: dict[str, Any], tenant_id: str, candidate_id: str) -> bool:
    async with get_sessionmaker()() as session, session.begin():
        await session.execute(
            text("SELECT set_config('app.current_tenant', :tenant_id, true)"),
            {"tenant_id": tenant_id},
        )
        return await run_cv_analysis(
            session,
            get_storage(),
            get_llm(),
            tenant_id=UUID(tenant_id),
            candidate_id=UUID(candidate_id),
        )


async def generate_technical_exam(ctx: dict[str, Any], tenant_id: str, exam_id: str) -> bool:
    from app.modules.exams.generation import run_exam_generation

    async with get_sessionmaker()() as session, session.begin():
        await session.execute(
            text("SELECT set_config('app.current_tenant', :tenant_id, true)"),
            {"tenant_id": tenant_id},
        )
        return await run_exam_generation(
            session, get_llm(), tenant_id=UUID(tenant_id), exam_id=UUID(exam_id)
        )


async def grade_exam_result(ctx: dict[str, Any], tenant_id: str, result_id: str) -> bool:
    from app.modules.exams.grading import run_exam_grading

    async with get_sessionmaker()() as session, session.begin():
        await session.execute(
            text("SELECT set_config('app.current_tenant', :tenant_id, true)"),
            {"tenant_id": tenant_id},
        )
        return await run_exam_grading(
            session, get_llm(), tenant_id=UUID(tenant_id), result_id=UUID(result_id)
        )


async def ocr_exam_scan(ctx: dict[str, Any], tenant_id: str, result_id: str) -> bool:
    from app.core.storage import get_proctoring_storage
    from app.modules.exams.ocr import run_exam_ocr

    async with get_sessionmaker()() as session, session.begin():
        await session.execute(
            text("SELECT set_config('app.current_tenant', :tenant_id, true)"),
            {"tenant_id": tenant_id},
        )
        return await run_exam_ocr(
            session,
            get_proctoring_storage(),
            get_llm(),
            tenant_id=UUID(tenant_id),
            result_id=UUID(result_id),
        )


async def explain_ranking(ctx: dict[str, Any], tenant_id: str, snapshot_id: str) -> bool:
    from app.modules.analytics.service import run_ranking_explanation

    async with get_sessionmaker()() as session, session.begin():
        await session.execute(
            text("SELECT set_config('app.current_tenant', :tenant_id, true)"),
            {"tenant_id": tenant_id},
        )
        return await run_ranking_explanation(
            session, get_llm(), tenant_id=UUID(tenant_id), snapshot_id=UUID(snapshot_id)
        )
