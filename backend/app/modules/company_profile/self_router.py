from typing import Annotated

from fastapi import APIRouter, Depends, File, UploadFile

from app.core.security.dependencies import CurrentTenantId, require_role
from app.core.security.keycloak import Role
from app.core.storage import StoragePort, get_logos_storage
from app.db.session import TenantScopedSession
from app.modules.company_profile.repository import CompanyProfileRepository
from app.modules.company_profile.schemas import (
    CompanyProfileRead,
    CompanyProfileUpdate,
    ProfileImageUploadRead,
)
from app.modules.company_profile.service import CompanyProfileService
from app.modules.tenants.repository import TenantRepository
from app.modules.users.dependencies import CurrentAppUser

router = APIRouter(prefix="/api/v1/tenant", tags=["company-profile"])


def _service(
    session: TenantScopedSession,
    storage: Annotated[StoragePort, Depends(get_logos_storage)],
) -> CompanyProfileService:
    return CompanyProfileService(
        CompanyProfileRepository(session), TenantRepository(session), storage
    )


ServiceDep = Annotated[CompanyProfileService, Depends(_service)]


@router.get("/public-profile", response_model=CompanyProfileRead)
async def get_public_profile(
    service: ServiceDep, tenant_id: CurrentTenantId
) -> CompanyProfileRead:
    """Cualquier usuario del tenant lo lee; solo tenant_admin lo edita."""
    return await service.get(tenant_id)


@router.patch(
    "/public-profile",
    response_model=CompanyProfileRead,
    dependencies=[Depends(require_role(Role.TENANT_ADMIN))],
)
async def update_public_profile(
    service: ServiceDep,
    tenant_id: CurrentTenantId,
    actor: CurrentAppUser,
    data: CompanyProfileUpdate,
) -> CompanyProfileRead:
    return await service.update(tenant_id, actor, data)


@router.post(
    "/public-profile/images",
    response_model=ProfileImageUploadRead,
    status_code=201,
    dependencies=[Depends(require_role(Role.TENANT_ADMIN))],
)
async def upload_profile_image(
    service: ServiceDep,
    tenant_id: CurrentTenantId,
    file: Annotated[UploadFile, File()],
) -> ProfileImageUploadRead:
    """Imagen para un bloque del editor (PNG/JPEG, máx 5 MB); la URL resultante
    se pega en el bloque `image` — se sirve pública, igual que el logo."""
    data = await file.read()
    url = await service.upload_image(
        tenant_id, content_type=file.content_type or "application/octet-stream", data=data
    )
    return ProfileImageUploadRead(url=url)
