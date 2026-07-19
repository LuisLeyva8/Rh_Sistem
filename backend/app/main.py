from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import structlog
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from redis.asyncio import Redis
from sqlalchemy import text

from app.core.audit import register_audit_middleware
from app.core.config import get_settings
from app.core.error_handlers import register_error_handlers
from app.core.headers import register_security_headers
from app.core.logging import configure_logging
from app.core.ratelimit import dispose_redis
from app.core.storage import ensure_buckets
from app.db.session import dispose_engine, get_engine
from app.modules.ai.router import router as ai_router
from app.modules.analytics.router import router as analytics_router
from app.modules.audit.router import router as audit_router
from app.modules.candidate_portal.router import router as candidate_portal_router
from app.modules.candidates.router import interviewer_scoped_router as candidates_interviewer_router
from app.modules.candidates.router import router as candidates_router
from app.modules.company_profile.self_router import router as company_profile_router
from app.modules.documents.router import router as documents_router
from app.modules.exams.router import assignment_router as exam_assignment_router
from app.modules.exams.router import review_router as exam_review_router
from app.modules.exams.router import router as exams_router
from app.modules.interviews.router import interviewer_router as interviews_interviewer_router
from app.modules.interviews.router import router as interviews_router
from app.modules.job_applications.router import router as job_applications_router
from app.modules.messaging.router import router as messages_router
from app.modules.messaging.router import templates_router as message_templates_router
from app.modules.proctoring.router import portal_router as proctoring_portal_router
from app.modules.proctoring.router import router as proctoring_router
from app.modules.psychometrics.router import admin_router as psychometrics_admin_router
from app.modules.psychometrics.router import assignment_router as psychometrics_assign_router
from app.modules.psychometrics.router import router as psychometrics_router
from app.modules.public.router import router as public_router
from app.modules.rules.router import router as rules_router
from app.modules.tenants.router import router as tenants_admin_router
from app.modules.tenants.self_router import router as tenant_self_router
from app.modules.users.router import router as users_router
from app.modules.vacancies.router import interviewer_scoped_router as vacancies_interviewer_router
from app.modules.vacancies.router import router as vacancies_router
from app.modules.workflows.router import candidate_workflow_router
from app.modules.workflows.router import router as workflows_router

logger = structlog.get_logger(__name__)

# Presente solo en la imagen combinada (ver Dockerfile raíz): frontend build
# copiado a /app/static junto al paquete backend.
STATIC_DIR = Path(__file__).resolve().parent.parent / "static"


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    if settings.environment != "dev" and (leaked := settings.default_secrets_in_use()):
        raise RuntimeError(
            f"Secretos con valor de desarrollo en '{settings.environment}': {leaked}"
        )
    await ensure_buckets()
    logger.info("app_startup", environment=settings.environment)
    yield
    await dispose_redis()
    await dispose_engine()
    logger.info("app_shutdown")


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level)

    app = FastAPI(
        title="RH-Talent.net API",
        version="0.1.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_error_handlers(app)
    register_audit_middleware(app)
    register_security_headers(app)
    app.include_router(users_router)
    app.include_router(tenants_admin_router)
    app.include_router(tenant_self_router)
    app.include_router(company_profile_router)
    app.include_router(vacancies_router)
    app.include_router(vacancies_interviewer_router)
    app.include_router(candidates_router)
    app.include_router(candidates_interviewer_router)
    app.include_router(job_applications_router)
    app.include_router(workflows_router)
    app.include_router(candidate_workflow_router)
    app.include_router(rules_router)
    app.include_router(psychometrics_admin_router)
    app.include_router(psychometrics_router)
    app.include_router(psychometrics_assign_router)
    app.include_router(candidate_portal_router)
    app.include_router(public_router)
    app.include_router(documents_router)
    app.include_router(ai_router)
    app.include_router(exams_router)
    app.include_router(exam_assignment_router)
    app.include_router(exam_review_router)
    app.include_router(interviews_router)
    app.include_router(interviews_interviewer_router)
    app.include_router(message_templates_router)
    app.include_router(messages_router)
    app.include_router(analytics_router)
    app.include_router(proctoring_portal_router)
    app.include_router(proctoring_router)
    app.include_router(audit_router)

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

    if STATIC_DIR.is_dir():
        app.mount(
            "/assets", StaticFiles(directory=STATIC_DIR / "assets"), name="static-assets"
        )

        @app.get("/{full_path:path}", include_in_schema=False)
        async def spa_fallback(full_path: str) -> FileResponse:
            if full_path.startswith("api/") or full_path in {"health", "health/ready"}:
                raise HTTPException(status_code=404)
            return FileResponse(STATIC_DIR / "index.html")

    return app


app = create_app()
