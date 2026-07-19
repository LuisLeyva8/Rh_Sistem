from typing import Any

import structlog
from arq import cron
from arq.connections import RedisSettings

import app.db.all_models  # noqa: F401  (registra todos los mappers antes de correr jobs)
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.core.storage import ensure_buckets
from app.db.session import dispose_engine
from app.modules.ai.tasks import (
    analyze_candidate_cv,
    explain_ranking,
    generate_technical_exam,
    grade_exam_result,
    ocr_exam_scan,
)
from app.modules.proctoring.tasks import consolidate_proctoring_video, verify_face_evidence
from app.worker.cron import deliver_queued_messages, evaluate_schedule_rules, purge_audit_log

logger = structlog.get_logger(__name__)


async def ping(ctx: dict[str, Any]) -> str:
    """Tarea de humo para verificar que el worker procesa jobs."""
    logger.info("worker_ping")
    return "pong"


async def startup(ctx: dict[str, Any]) -> None:
    settings = get_settings()
    configure_logging(settings.log_level)
    await ensure_buckets()
    logger.info("worker_startup", environment=settings.environment)


async def shutdown(ctx: dict[str, Any]) -> None:
    await dispose_engine()
    logger.info("worker_shutdown")


class WorkerSettings:
    """Configuración de arq. Las tareas de dominio restantes (OCR,
    mensajería) se registran aquí en fases posteriores."""

    functions = [
        ping,
        analyze_candidate_cv,
        generate_technical_exam,
        grade_exam_result,
        explain_ranking,
        ocr_exam_scan,
        consolidate_proctoring_video,
        verify_face_evidence,
    ]
    cron_jobs = [
        # Reglas temporales (Fase 4): corrida horaria al minuto 0.
        cron(evaluate_schedule_rules, minute=0),
        # Outbox de mensajería (Fase 8): entrega cada minuto.
        cron(deliver_queued_messages, second=0),
        # Retención de bitácora (Fase 11): purga diaria a las 03:00.
        cron(purge_audit_log, hour=3, minute=0),
    ]
    on_startup = startup
    on_shutdown = shutdown
    redis_settings = RedisSettings.from_dsn(get_settings().redis_url)
