"""Puerto de envío de mensajes (email/WhatsApp/SMS), mismo patrón que
IdentityAdminPort/StoragePort: Protocol como puerto, fake en tests.

En dev el adapter solo registra en el log estructurado (no hay SMTP ni
proveedor de WhatsApp/SMS aprovisionado); los adapters reales se conectan
aquí sin tocar el resto del sistema.
"""
from typing import Protocol

import structlog

from app.modules.workflows.blocks import MessageChannel

logger = structlog.get_logger(__name__)


class MessageSenderPort(Protocol):
    async def send(
        self, *, channel: MessageChannel, recipient: str, subject: str | None, body: str
    ) -> None: ...


class LoggingMessageSender:
    """Adapter de desarrollo: 'entrega' escribiendo al log."""

    async def send(
        self, *, channel: MessageChannel, recipient: str, subject: str | None, body: str
    ) -> None:
        logger.info(
            "message_delivered_log_only",
            channel=channel.value,
            recipient=recipient,
            subject=subject,
            body_length=len(body),
        )


_default_sender = LoggingMessageSender()


def get_message_sender() -> MessageSenderPort:
    """Factory del adapter; los tests y los adapters reales la reemplazan."""
    return _default_sender
