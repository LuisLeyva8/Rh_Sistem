from typing import Any

import structlog
from arq import cron
from arq.connections import RedisSettings

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.db.session import dispose_engine
from app.worker.cron import evaluate_schedule_rules

logger = structlog.get_logger(__name__)


async def ping(ctx: dict[str, Any]) -> str:
    """Tarea de humo para verificar que el worker procesa jobs."""
    logger.info("worker_ping")
    return "pong"


async def startup(ctx: dict[str, Any]) -> None:
    settings = get_settings()
    configure_logging(settings.log_level)
    logger.info("worker_startup", environment=settings.environment)


async def shutdown(ctx: dict[str, Any]) -> None:
    await dispose_engine()
    logger.info("worker_shutdown")


class WorkerSettings:
    """Configuración de arq. Las tareas de dominio (IA, OCR, mensajería)
    se registran aquí en fases posteriores."""

    functions = [ping]
    # Reglas temporales (Fase 4): corrida horaria al minuto 0.
    cron_jobs = [cron(evaluate_schedule_rules, minute=0)]
    on_startup = startup
    on_shutdown = shutdown
    redis_settings = RedisSettings.from_dsn(get_settings().redis_url)
