from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

import structlog
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from redis.asyncio import Redis
from sqlalchemy import text

from app.core.config import get_settings
from app.core.error_handlers import register_error_handlers
from app.core.logging import configure_logging
from app.db.session import dispose_engine, get_engine
from app.modules.candidate_portal.router import router as candidate_portal_router
from app.modules.candidates.router import router as candidates_router
from app.modules.documents.router import router as documents_router
from app.modules.psychometrics.router import admin_router as psychometrics_admin_router
from app.modules.psychometrics.router import assignment_router as psychometrics_assign_router
from app.modules.psychometrics.router import router as psychometrics_router
from app.modules.rules.router import router as rules_router
from app.modules.tenants.router import router as tenants_admin_router
from app.modules.users.router import router as users_router
from app.modules.vacancies.router import router as vacancies_router
from app.modules.workflows.router import candidate_workflow_router
from app.modules.workflows.router import router as workflows_router

logger = structlog.get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    logger.info("app_startup", environment=get_settings().environment)
    yield
    await dispose_engine()
    logger.info("app_shutdown")


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level)

    app = FastAPI(
        title="RH-Connect API",
        version="0.1.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_error_handlers(app)
    app.include_router(users_router)
    app.include_router(tenants_admin_router)
    app.include_router(vacancies_router)
    app.include_router(candidates_router)
    app.include_router(workflows_router)
    app.include_router(candidate_workflow_router)
    app.include_router(rules_router)
    app.include_router(psychometrics_admin_router)
    app.include_router(psychometrics_router)
    app.include_router(psychometrics_assign_router)
    app.include_router(candidate_portal_router)
    app.include_router(documents_router)

    @app.get("/health", tags=["health"])
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/health/ready", tags=["health"])
    async def health_ready() -> JSONResponse:
        components: dict[str, Any] = {}

        try:
            async with get_engine().connect() as conn:
                await conn.execute(text("SELECT 1"))
            components["postgres"] = "ok"
        except Exception as exc:  # noqa: BLE001 - health check reporta cualquier fallo
            components["postgres"] = f"error: {exc.__class__.__name__}"

        try:
            redis: Redis = Redis.from_url(settings.redis_url)
            try:
                await redis.ping()
                components["redis"] = "ok"
            finally:
                await redis.aclose()
        except Exception as exc:  # noqa: BLE001
            components["redis"] = f"error: {exc.__class__.__name__}"

        healthy = all(v == "ok" for v in components.values())
        return JSONResponse(
            status_code=200 if healthy else 503,
            content={"status": "ok" if healthy else "degraded", "components": components},
        )

    return app


app = create_app()
