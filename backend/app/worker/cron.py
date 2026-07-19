"""Tareas periódicas del worker arq.

- `evaluate_schedule_rules` (cada hora): reglas temporales
  (`event_type=schedule`, ej. "sin respuesta en 3 días → recordatorio") de
  cada tenant contra sus candidatos activos.
- `deliver_queued_messages` (cada minuto): entrega el outbox de mensajería
  vía el puerto de envío.
- `purge_audit_log` (diaria): borra filas de `audit_log` más viejas que
  `settings.audit_log_retention_days`.

Cada tenant se procesa en su propia transacción con el GUC
`app.current_tenant` (RLS), igual que un request.
"""
from datetime import timedelta
from typing import Any
from uuid import UUID

import structlog
from sqlalchemy import select, text

from app.core.config import get_settings
from app.db.session import get_sessionmaker
from app.modules.ai.queue import get_job_queue
from app.modules.messaging.adapters import get_message_sender
from app.modules.messaging.delivery import deliver_queued
from app.modules.messaging.models import Message, MessageStatus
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
                executed = await RulesEngine(
                    session, queue=get_job_queue()
                ).run_schedule_rules(tenant_id)
                total += executed
        except Exception:  # noqa: BLE001 - un tenant con error no frena a los demás
            logger.exception("schedule_rules_tenant_failed", tenant_id=str(tenant_id))
    logger.info(
        "schedule_rules_run", tenants=len(tenant_ids), executions=total
    )
    return total


async def _tenants_with_queued_messages() -> list[UUID]:
    async with get_sessionmaker()() as session, session.begin():
        await session.execute(text("SELECT set_config('app.bypass_rls', 'on', true)"))
        result = await session.scalars(
            select(Message.tenant_id)
            .where(Message.status == MessageStatus.QUEUED)
            .distinct()
        )
        return list(result)


async def deliver_queued_messages(ctx: dict[str, Any]) -> int:
    """Entrega el outbox de todos los tenants. Devuelve mensajes enviados."""
    total = 0
    sender = get_message_sender()
    tenant_ids = await _tenants_with_queued_messages()
    for tenant_id in tenant_ids:
        try:
            async with get_sessionmaker()() as session, session.begin():
                await session.execute(
                    text("SELECT set_config('app.current_tenant', :tenant_id, true)"),
                    {"tenant_id": str(tenant_id)},
                )
                total += await deliver_queued(session, sender, tenant_id)
        except Exception:  # noqa: BLE001 - un tenant con error no frena a los demás
            logger.exception("outbox_tenant_failed", tenant_id=str(tenant_id))
    return total


async def purge_audit_log(ctx: dict[str, Any]) -> int:
    """Borra entradas de audit_log con más de `audit_log_retention_days`.

    Cruza todos los tenants en una sola sentencia (append-only, sin lógica
    de negocio por tenant) bajo `app.bypass_rls`, el único GUC que la
    política DELETE de la tabla acepta.
    """
    retention_days = get_settings().audit_log_retention_days
    async with get_sessionmaker()() as session, session.begin():
        await session.execute(text("SELECT set_config('app.bypass_rls', 'on', true)"))
        result = await session.execute(
            text(
                "DELETE FROM audit_log WHERE created_at < now() - :retention * interval '1 day'"
            ),
            {"retention": retention_days},
        )
        deleted = result.rowcount or 0
    logger.info("audit_log_purged", deleted=deleted, retention_days=retention_days)
    return deleted
