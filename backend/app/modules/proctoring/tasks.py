"""Task arq de proctoring. Mismo patrón que `app.modules.ai.tasks`: abre su
transacción con el GUC del tenant y delega al ejecutor real."""
from typing import Any
from uuid import UUID

from sqlalchemy import text

from app.core.storage import get_proctoring_storage
from app.db.session import get_sessionmaker
from app.modules.ai.llm import get_llm
from app.modules.proctoring.service import run_video_consolidation
from app.modules.proctoring.verification import run_face_verification


async def consolidate_proctoring_video(
    ctx: dict[str, Any], tenant_id: str, session_id: str
) -> bool:
    async with get_sessionmaker()() as session, session.begin():
        await session.execute(
            text("SELECT set_config('app.current_tenant', :tenant_id, true)"),
            {"tenant_id": tenant_id},
        )
        return await run_video_consolidation(
            session,
            get_proctoring_storage(),
            tenant_id=UUID(tenant_id),
            session_id=UUID(session_id),
        )


async def verify_face_evidence(ctx: dict[str, Any], tenant_id: str, event_id: str) -> bool:
    async with get_sessionmaker()() as session, session.begin():
        await session.execute(
            text("SELECT set_config('app.current_tenant', :tenant_id, true)"),
            {"tenant_id": tenant_id},
        )
        return await run_face_verification(
            session,
            get_proctoring_storage(),
            get_llm(),
            tenant_id=UUID(tenant_id),
            event_id=UUID(event_id),
        )
