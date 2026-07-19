"""Bolsa de trabajo pública: sin Keycloak, sin cuenta. Solo rate-limit por
IP como defensa (ver app/core/ratelimit.py) — mismo patrón que
candidate_portal, el otro router 100% público de la plataforma."""
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile
from pydantic import EmailStr, TypeAdapter, ValidationError

from app.core.exceptions import DomainError, NotFoundError
from app.core.pagination import Page
from app.core.ratelimit import rate_limit
from app.core.storage import StoragePort, get_storage
from app.db.session import PlatformSession
from app.modules.company_profile.repository import CompanyProfileRepository
from app.modules.job_applications.repository import JobApplicationRepository
from app.modules.job_applications.service import JobApplicationService
from app.modules.public.mappers import to_detail, to_summary
from app.modules.public.repository import PublicJobRepository
from app.modules.public.schemas import (
    ApplyResponse,
    PublicCompanyRead,
    PublicJobFilterParams,
    PublicVacancyRead,
    PublicVacancySummary,
)
from app.modules.tenants.repository import TenantRepository

_email_adapter = TypeAdapter(EmailStr)

router = APIRouter(
    prefix="/api/v1/public",
    tags=["public"],
    dependencies=[Depends(rate_limit("public-site", limit=120, window_seconds=60))],
)

FilterQuery = Annotated[PublicJobFilterParams, Query()]


@router.get("/jobs", response_model=Page[PublicVacancySummary])
async def list_public_jobs(
    session: PlatformSession, params: FilterQuery
) -> Page[PublicVacancySummary]:
    rows, total = await PublicJobRepository(session).list(
        category=params.category,
        location=params.location,
        seniority=params.seniority,
        contract_type=params.contract_type,
        work_mode=params.work_mode,
        salary_min=params.salary_min,
        salary_max=params.salary_max,
        posted_after=params.posted_after,
        q=params.q,
        limit=params.size,
        offset=params.offset,
    )
    return Page(
        items=[to_summary(v, t, p) for v, t, p in rows],
        total=total,
        page=params.page,
        size=params.size,
    )


@router.get("/jobs/{vacancy_id}", response_model=PublicVacancyRead)
async def get_public_job(session: PlatformSession, vacancy_id: UUID) -> PublicVacancyRead:
    row = await PublicJobRepository(session).get(vacancy_id)
    if row is None:
        raise NotFoundError("Vacancy not found")
    vacancy, tenant, profile = row
    return to_detail(vacancy, tenant, profile)


@router.get("/companies/{slug}", response_model=PublicCompanyRead)
async def get_public_company(session: PlatformSession, slug: str) -> PublicCompanyRead:
    tenant = await TenantRepository(session).get_by_slug(slug)
    profile = await CompanyProfileRepository(session).get(tenant.id) if tenant else None
    if tenant is None or profile is None or not profile.is_published:
        # 404 genérico: no revela si el slug existe pero está despublicado.
        raise NotFoundError("Company not found")
    positions = await PublicJobRepository(session).list_open_for_tenant(tenant.id)
    return PublicCompanyRead(
        slug=tenant.slug,
        name=tenant.name,
        logo_url=tenant.logo_url,
        mode=profile.mode,
        html_content=profile.html_content,
        blocks=profile.blocks,
        open_positions=[to_summary(v, tenant, profile) for v in positions],
    )


@router.post(
    "/jobs/{vacancy_id}/apply",
    response_model=ApplyResponse,
    status_code=201,
    # La postulación es el blanco de spam/abuso: límite propio, más estricto
    # que el de navegación general del router.
    dependencies=[Depends(rate_limit("public-apply", limit=5, window_seconds=60))],
)
async def apply_to_job(
    session: PlatformSession,
    storage: Annotated[StoragePort, Depends(get_storage)],
    vacancy_id: UUID,
    file: Annotated[UploadFile, File()],
    full_name: Annotated[str, Form(min_length=1, max_length=200)],
    email: Annotated[str, Form()],
    phone: Annotated[str | None, Form()] = None,
    # Honeypot: campo invisible para humanos vía CSS. Los bots que rellenan
    # todo el formulario caen aquí; si viene no-vacío se responde éxito sin
    # persistir nada, sin delatar la trampa a quien la está probando.
    website: Annotated[str, Form()] = "",
) -> ApplyResponse:
    if website:
        return ApplyResponse(message="Postulación recibida")

    try:
        valid_email = _email_adapter.validate_python(email)
    except ValidationError as exc:
        raise DomainError("Invalid email") from exc

    vacancy = await PublicJobRepository(session).get_open_accepting(vacancy_id)
    if vacancy is None:
        raise NotFoundError("Vacancy not found")

    data = await file.read()
    service = JobApplicationService(JobApplicationRepository(session), storage)
    await service.apply(
        vacancy,
        full_name=full_name,
        email=valid_email,
        phone=phone,
        file_name=file.filename or "cv",
        content_type=file.content_type or "application/octet-stream",
        data=data,
    )
    return ApplyResponse(message="Postulación recibida, en breve la revisará la empresa")
