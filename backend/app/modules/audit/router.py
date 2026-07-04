from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.core.pagination import Page, PageParams
from app.core.security.dependencies import CurrentTenantId, require_role
from app.core.security.keycloak import Role
from app.db.session import TenantScopedSession
from app.modules.audit.repository import AuditLogRepository
from app.modules.audit.schemas import AuditLogRead

router = APIRouter(
    prefix="/api/v1/audit-log",
    tags=["audit"],
    dependencies=[Depends(require_role(Role.TENANT_ADMIN))],
)

PageQuery = Annotated[PageParams, Query()]


@router.get("", response_model=Page[AuditLogRead])
async def list_audit_log(
    session: TenantScopedSession, tenant_id: CurrentTenantId, params: PageQuery
) -> Page[AuditLogRead]:
    """Bitácora de acciones del tenant, más reciente primero."""
    rows, total = await AuditLogRepository(session).list_by_tenant(
        tenant_id, offset=params.offset, limit=params.size
    )
    return Page(
        items=[AuditLogRead.model_validate(r) for r in rows],
        total=total,
        page=params.page,
        size=params.size,
    )
