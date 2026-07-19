"""Puerto de envío de mensajes (email/WhatsApp/SMS), mismo patrón que
IdentityAdminPort/StoragePort: Protocol como puerto, fake en tests.

EMAIL se entrega real vía SMTP (`aiosmtplib`). WhatsApp/SMS no tienen
proveedor contratado todavía: siguen "entregándose" solo al log hasta que se
conecte uno — el adapter real se conecta aquí sin tocar el resto del sistema.
"""
from email.message import EmailMessage
from typing import Protocol

import aiosmtplib
import structlog

from app.core.config import get_settings
from app.modules.workflows.blocks import MessageChannel

logger = structlog.get_logger(__name__)


class MessageSenderPort(Protocol):
    async def send(
        self,
        *,
        channel: MessageChannel,
        recipient: str,
        subject: str | None,
        body: str,
        html_body: str | None = None,
        from_name: str | None = None,
    ) -> None: ...


class LoggingMessageSender:
    """Adapter de desarrollo/fallback: 'entrega' escribiendo al log."""

    async def send(
        self,
        *,
        channel: MessageChannel,
        recipient: str,
        subject: str | None,
        body: str,
        html_body: str | None = None,
        from_name: str | None = None,
    ) -> None:
        logger.info(
            "message_delivered_log_only",
            channel=channel.value,
            recipient=recipient,
            subject=subject,
            body_length=len(body),
            html=html_body is not None,
            from_name=from_name,
        )


class SmtpMessageSender:
    """Entrega EMAIL real por SMTP. WhatsApp/SMS delegan al logger: sin
    proveedor contratado todavía."""

    def __init__(self) -> None:
        settings = get_settings()
        self._host = settings.smtp_host
        self._port = settings.smtp_port
        self._user = settings.smtp_user
        self._password = settings.smtp_password
        self._from_email = settings.smtp_from_email
        self._from_name = settings.smtp_from_name
        self._use_tls = settings.smtp_use_tls
        self._timeout = settings.smtp_timeout_seconds
        self._fallback = LoggingMessageSender()

    async def send(
        self,
        *,
        channel: MessageChannel,
        recipient: str,
        subject: str | None,
        body: str,
        html_body: str | None = None,
        from_name: str | None = None,
    ) -> None:
        if channel != MessageChannel.EMAIL:
            await self._fallback.send(
                channel=channel, recipient=recipient, subject=subject, body=body
            )
            return

        display_name = from_name or self._from_name
        message = EmailMessage()
        message["From"] = f"{display_name} <{self._from_email}>"
        message["To"] = recipient
        message["Subject"] = subject or display_name
        message.set_content(body)
        if html_body:
            message.add_alternative(html_body, subtype="html")

        # 465 = TLS implícito desde la conexión (aiosmtplib: use_tls); otros
        # puertos (ej. 587) negocian TLS después del saludo (start_tls). Con
        # start_tls en 465 el server nunca manda el saludo en plano y aiosmtplib
        # cuelga hasta el timeout.
        implicit_tls = self._use_tls and self._port == 465
        await aiosmtplib.send(
            message,
            hostname=self._host,
            port=self._port,
            username=self._user or None,
            password=self._password or None,
            use_tls=implicit_tls,
            start_tls=self._use_tls and not implicit_tls,
            timeout=self._timeout,
        )
        logger.info("message_delivered_smtp", recipient=recipient, subject=subject)


def get_message_sender() -> MessageSenderPort:
    """Dependencia/factory; los tests la sobreescriben con un fake. Sin
    SMTP_HOST configurado cae a solo-log (dev): el resto de la plataforma
    funciona normal."""
    if get_settings().smtp_host:
        return SmtpMessageSender()
    return LoggingMessageSender()
