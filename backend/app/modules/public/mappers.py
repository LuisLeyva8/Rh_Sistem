from app.modules.company_profile.models import TenantPublicProfile
from app.modules.public.schemas import PublicCompanyBlock, PublicVacancyRead, PublicVacancySummary
from app.modules.tenants.models import Tenant
from app.modules.vacancies.models import Vacancy


def _company_block(tenant: Tenant, profile: TenantPublicProfile) -> PublicCompanyBlock | None:
    """La empresa solo se identifica si eligió publicar su perfil — si no,
    el visitante ve la vacante sin saber a qué empresa pertenece."""
    if not profile.is_published:
        return None
    return PublicCompanyBlock(slug=tenant.slug, name=tenant.name, logo_url=tenant.logo_url)


def to_summary(
    vacancy: Vacancy, tenant: Tenant, profile: TenantPublicProfile
) -> PublicVacancySummary:
    return PublicVacancySummary(
        id=vacancy.id,
        title=vacancy.title,
        area=vacancy.area,
        location=vacancy.location,
        seniority=vacancy.seniority,
        contract_type=vacancy.contract_type,
        work_mode=vacancy.work_mode,
        salary_min=vacancy.salary_min,
        salary_max=vacancy.salary_max,
        currency=vacancy.currency,
        created_at=vacancy.created_at,
        company=_company_block(tenant, profile),
    )


def to_detail(vacancy: Vacancy, tenant: Tenant, profile: TenantPublicProfile) -> PublicVacancyRead:
    return PublicVacancyRead(
        **to_summary(vacancy, tenant, profile).model_dump(),
        description=vacancy.description,
        requirements=vacancy.requirements,
    )
