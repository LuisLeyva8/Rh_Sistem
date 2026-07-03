"""Tareas periódicas del worker arq.

`evaluate_schedule_rules` corre cada hora: evalúa las reglas temporales
(`event_type=schedule`, ej. "sin respuesta en 3 días → recordatorio") de cada
tenant contra sus candidatos activos. Cada tenant se procesa en su propia
transacción con el GUC `app.current_tenant` (RLS), igual que un request.
"""
from typing import Any
from uuid import UUID

import structlog
from sqlalchemy import select, text

from app.db.session import get_sessionmaker
from app.modules.rules.engine import RulesEngine
from app.modules.rules.models import Rule, RuleEventType

logger = structlog.get_logger(__name__)


async def _tenants_with_schedule_rules() -> list[UUID]:
    async with get_sessionmaker()() as session, session.begin():
        await session.execute(text("SELECT set_config('app.bypass_rls', 'on', true)"))
        result = await session.scalars(
            select(Rule.tenant_id)
            .where(Rule.event_type == RuleEventType.SCHEDULE, Rule.is_active.is_(True))
            .distinct()
        )
        return list(result)


async def evaluate_schedule_rules(ctx: dict[str, Any]) -> int:
    """Devuelve el total de ejecuciones de reglas registradas en la corrida."""
    total = 0
    tenant_ids = await _tenants_with_schedule_rules()
    for tenant_id in tenant_ids:
        try:
            async with get_sessionmaker()() as session, session.begin():
                await session.execute(
                    text("SELECT set_config('app.current_tenant', :tenant_id, true)"),
                    {"tenant_id": str(tenant_id)},
                )
                executed = await RulesEngine(session).run_schedule_rules(tenant_id)
                total += executed
        except Exception:  # noqa: BLE001 - un tenant con error no frena a los demás
            logger.exception("schedule_rules_tenant_failed", tenant_id=str(tenant_id))
    logger.info(
        "schedule_rules_run", tenants=len(tenant_ids), executions=total
    )
    return total
