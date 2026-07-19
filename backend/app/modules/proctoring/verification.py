"""Verificación IA del evento `multiple_faces` (corre en el worker).

El cliente (MediaPipe en el navegador) no es confiable: reporta el evento y
sube una captura como evidencia. Acá se le pide una segunda opinión a un
modelo de visión sobre esa misma imagen y se corrige la severidad según lo
que realmente se ve — incluso si la sesión ya se cerró (el índice de
integridad frozen se recalcula con el severity corregido)."""
from __future__ import annotations

from decimal import Decimal
from typing import Any
from uuid import UUID

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.storage import StoragePort
from app.modules.ai.llm import LLMPort
from app.modules.ai.models import AiOperation, TenantUsageMetric
from app.modules.ai.prompts import FACE_VERIFICATION_PROMPT, render_prompt
from app.modules.ai.repository import UsageMetricRepository
from app.modules.proctoring.models import ProctoringEventType, ProctoringSeverity
from app.modules.proctoring.repository import ProctoringRepository
from app.modules.proctoring.service import compute_integrity

logger = structlog.get_logger(__name__)

FACE_VERIFICATION_SYSTEM = (
    "Eres un verificador visual meticuloso. Cuentas rostros humanos reales "
    "en una imagen y respondes solo con el JSON pedido."
)

FACE_VERIFICATION_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {"face_count": {"type": "integer"}},
    "required": ["face_count"],
    "additionalProperties": False,
}


async def run_face_verification(
    session: AsyncSession,
    storage: StoragePort,
    llm: LLMPort,
    *,
    tenant_id: UUID,
    event_id: UUID,
) -> bool:
    repo = ProctoringRepository(session)
    event = await repo.get_event(tenant_id, event_id)
    if event is None or event.evidence_object_key is None:
        logger.warning("face_verification_missing_evidence", event_id=str(event_id))
        return False
    if event.event_type != ProctoringEventType.MULTIPLE_FACES:
        logger.warning("face_verification_wrong_event_type", event_id=str(event_id))
        return False

    image_bytes = await storage.get_object(event.evidence_object_key)
    image_media_type = (
        "image/png" if event.evidence_object_key.endswith(".png") else "image/jpeg"
    )
    llm_result = await llm.generate_structured(
        system=FACE_VERIFICATION_SYSTEM,
        user_text=render_prompt(FACE_VERIFICATION_PROMPT),
        schema=FACE_VERIFICATION_SCHEMA,
        image=image_bytes,
        image_media_type=image_media_type,
    )
    face_count = int(llm_result.data["face_count"])

    usage = UsageMetricRepository(session)
    usage.add(
        TenantUsageMetric(
            tenant_id=tenant_id,
            operation=AiOperation.FACE_VERIFICATION,
            model=llm_result.model,
            prompt_version=FACE_VERIFICATION_PROMPT,
            input_tokens=llm_result.input_tokens,
            output_tokens=llm_result.output_tokens,
            resource_id=event_id,
        )
    )
    await usage.flush()

    # Confirmado (>=2 rostros reales) mantiene HIGH; si la IA solo ve un
    # rostro (o ninguno), lo más probable es que haya sido un falso
    # positivo del detector del navegador (reflejo, foto de fondo, etc.).
    event.severity = (
        ProctoringSeverity.HIGH if face_count >= 2 else ProctoringSeverity.LOW
    )
    event.details = {**(event.details or {}), "face_verification": {"face_count": face_count}}

    session_row = await repo.get_session(tenant_id, event.session_id)
    if session_row is not None:
        events = await repo.list_events(tenant_id, session_row.id)
        session_row.integrity_score = Decimal(str(compute_integrity(events)))
    await repo.flush()
    logger.info(
        "face_verification_done",
        event_id=str(event_id),
        face_count=face_count,
        severity=event.severity.value,
    )
    return True
