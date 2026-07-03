"""Puerto de cola de jobs (arq/Redis).

La IA nunca corre en el request: los endpoints encolan y el worker procesa.
Protocol como puerto para poder capturar los jobs en tests sin Redis.
"""
from typing import Any, Protocol

import structlog
from arq import create_pool
from arq.connections import ArqRedis, RedisSettings

from app.core.config import get_settings

logger = structlog.get_logger(__name__)


class JobQueuePort(Protocol):
    async def enqueue(self, job_name: str, **kwargs: Any) -> None: ...


class ArqJobQueue:
    """Pool de Redis perezoso y compartido (una conexión por proceso)."""

    def __init__(self) -> None:
        self._pool: ArqRedis | None = None

    async def enqueue(self, job_name: str, **kwargs: Any) -> None:
        if self._pool is None:
            self._pool = await create_pool(
                RedisSettings.from_dsn(get_settings().redis_url)
            )
        await self._pool.enqueue_job(job_name, **kwargs)
        logger.info("job_enqueued", job=job_name)


_default_queue = ArqJobQueue()


def get_job_queue() -> JobQueuePort:
    """Dependencia FastAPI; los tests la sobreescriben con un fake."""
    return _default_queue
