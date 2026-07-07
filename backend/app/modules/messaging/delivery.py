"""Entrega del outbox de mensajes (corre en el cron del worker arq).

Un mensaje que falla queda `failed` con el detalle y NO se reintenta solo:
el RH lo ve en el expediente y puede reenviarlo. Un fallo no frena el lote.
"""
from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.messaging.adapters import MessageSenderPort
from app.modules.messaging.html_render import (
    DEFAULT_PRIMARY,
    DEFAULT_SECONDARY,
    render_email_html,
)
from app.modules.messaging.models import MessageStatus
from app.modules.messaging.repository import MessageRepository
from app.modules.tenants.models import Tenant
from app.modules.workflows.blocks import MessageChannel

logger = structlog.get_logger(__name__)


async def deliver_queued(
    session: AsyncSession, sender: MessageSenderPort, tenant_id: UUID
) -> int:
    """Entrega el lote `queued` del tenant. Devuelve cuántos quedaron `sent`."""
    messages = await MessageRepository(session).list_queued(tenant_id)
    tenant = await session.get(Tenant, tenant_id) if messages else None
    sent = 0
    for message in messages:
        html_body = None
        if message.channel == MessageChannel.EMAIL and tenant is not None:
            html_body = render_email_html(
                design=message.design,
                tenant_name=tenant.name,
                logo_url=tenant.logo_url,
                primary_color=tenant.primary_color or DEFAULT_PRIMARY,
                secondary_color=tenant.secondary_color or DEFAULT_SECONDARY,
                subject=message.subject,
                body=message.body,
            )
        try:
            await sender.send(
                channel=message.channel,
                recipient=message.recipient,
                subject=message.subject,
                body=message.body,
                html_body=html_body,
                from_name=tenant.name if tenant is not None else None,
            )
        except Exception as exc:  # noqa: BLE001 - un mensaje roto no frena el lote
            message.status = MessageStatus.FAILED
            message.error = f"{exc.__class__.__name__}: {exc}"
            logger.warning(
                "message_delivery_failed",
                message_id=str(message.id),
                channel=message.channel.value,
                error=message.error,
            )
            continue
        message.status = MessageStatus.SENT
        message.sent_at = datetime.now(UTC)
        message.error = None
        sent += 1
    if messages:
        await session.flush()
        logger.info(
            "outbox_delivered", tenant_id=str(tenant_id), sent=sent, total=len(messages)
        )
    return sent
