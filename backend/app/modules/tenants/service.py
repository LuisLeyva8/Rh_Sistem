from uuid import UUID

from sqlalchemy.exc import IntegrityError

from app.core.exceptions import ConflictError
from app.core.pagination import PageParams
from app.modules.tenants.exceptions import PlanNotFoundError, TenantNotFoundError
from app.modules.tenants.models import SubscriptionPlan, Tenant
from app.modules.tenants.repository import PlanRepository, TenantRepository
from app.modules.tenants.schemas import PlanCreate, PlanUpdate, TenantCreate, TenantUpdate


class TenantService:
    """Gestión de planes y empresas. Solo la usa el Super Administrador."""

    def __init__(self, tenants: TenantRepository, plans: PlanRepository) -> None:
        self._tenants = tenants
        self._plans = plans

    # --- Planes ---

    async def create_plan(self, data: PlanCreate) -> SubscriptionPlan:
        plan = SubscriptionPlan(**data.model_dump())
        try:
            return await self._plans.add(plan)
        except IntegrityError as exc:
            raise ConflictError("Plan name already exists") from exc

    async def update_plan(self, plan_id: UUID, data: PlanUpdate) -> SubscriptionPlan:
        plan = await self._plans.get(plan_id)
        if plan is None:
            raise PlanNotFoundError()
        for field, value in data.model_dump(exclude_unset=True).items():
            setattr(plan, field, value)
        return plan

    async def list_plans(self, params: PageParams) -> tuple[list[SubscriptionPlan], int]:
        return await self._plans.list(limit=params.size, offset=params.offset)

    # --- Tenants ---

    async def create_tenant(self, data: TenantCreate) -> Tenant:
        plan = await self._plans.get(data.plan_id)
        if plan is None or not plan.is_active:
            raise PlanNotFoundError()
        tenant = Tenant(**data.model_dump())
        try:
            return await self._tenants.add(tenant)
        except IntegrityError as exc:
            raise ConflictError("Tenant name already exists") from exc

    async def get_tenant(self, tenant_id: UUID) -> Tenant:
        tenant = await self._tenants.get(tenant_id)
        if tenant is None:
            raise TenantNotFoundError()
        return tenant

    async def update_tenant(self, tenant_id: UUID, data: TenantUpdate) -> Tenant:
        tenant = await self.get_tenant(tenant_id)
        changes = data.model_dump(exclude_unset=True)
        if "plan_id" in changes:
            plan = await self._plans.get(changes["plan_id"])
            if plan is None:
                raise PlanNotFoundError()
        for field, value in changes.items():
            setattr(tenant, field, value)
        return tenant

    async def list_tenants(self, params: PageParams) -> tuple[list[Tenant], int]:
        return await self._tenants.list(limit=params.size, offset=params.offset)
