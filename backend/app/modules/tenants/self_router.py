from typing import Annotated

from fastapi import APIRouter, Depends

from app.core.security.dependencies import CurrentTenantId, require_role
from app.core.security.keycloak import Role
from app.core.storage import StoragePort, get_logos_storage
from app.db.session import TenantScopedSession
from app.modules.tenants.repository import PlanRepository, TenantRepository
from app.modules.tenants.schemas import TenantAppearanceRead, TenantAppearanceUpdate
from app.modules.tenants.service import TenantService

router = APIRouter(prefix="/api/v1/tenant", tags=["tenant-self"])


def _tenant_service(
    session: TenantScopedSession,
    storage: Annotated[StoragePort, Depends(get_logos_storage)],
) -> TenantService:
    return TenantService(TenantRepository(session), PlanRepository(session), storage)


TenantServiceDep = Annotated[TenantService, Depends(_tenant_service)]


@router.get("/appearance", response_model=TenantAppearanceRead)
async def get_appearance(
    service: TenantServiceDep, tenant_id: CurrentTenantId
) -> TenantAppearanceRead:
    """Color y estilo visual de la propia empresa. Cualquier usuario del tenant
    lo lee (el tema se aplica a todos los roles), no solo tenant_admin."""
    return TenantAppearanceRead.model_validate(await service.get_tenant(tenant_id))


@router.patch(
    "/appearance",
    response_model=TenantAppearanceRead,
    dependencies=[Depends(require_role(Role.TENANT_ADMIN))],
)
async def update_appearance(
    service: TenantServiceDep, tenant_id: CurrentTenantId, data: TenantAppearanceUpdate
) -> TenantAppearanceRead:
    """Solo tenant_admin puede cambiar color/estilo de su empresa."""
    tenant = await service.update_appearance(tenant_id, data)
    return TenantAppearanceRead.model_validate(tenant)
