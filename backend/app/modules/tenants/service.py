from uuid import UUID, uuid4

from sqlalchemy.exc import IntegrityError

from app.core.exceptions import ConflictError
from app.core.pagination import PageParams
from app.core.storage import StoragePort
from app.core.uploads import validate_file_signature
from app.modules.documents.exceptions import FileTooLargeError, UnsupportedFileTypeError
from app.modules.tenants.exceptions import PlanNotFoundError, TenantNotFoundError
from app.modules.tenants.models import SubscriptionPlan, Tenant
from app.modules.tenants.repository import PlanRepository, TenantRepository
from app.modules.tenants.schemas import PlanCreate, PlanUpdate, TenantCreate, TenantUpdate

MAX_LOGO_BYTES = 5 * 1024 * 1024  # 5 MB
ALLOWED_LOGO_CONTENT_TYPES = ["image/png", "image/jpeg"]
LOGO_URL_EXPIRES_MINUTES = 60 * 24 * 7  # 7 días


class TenantService:
    """Gestión de planes y empresas. Solo la usa el Super Administrador."""

    def __init__(
        self,
        tenants: TenantRepository,
        plans: PlanRepository,
        storage: StoragePort | None = None,
    ) -> None:
        self._tenants = tenants
        self._plans = plans
        self._storage = storage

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

    async def upload_logo(
        self,
        tenant_id: UUID,
        *,
        content_type: str,
        data: bytes,
    ) -> Tenant:
        """Sube el logo a MinIO y actualiza `logo_url` con una URL firmada de larga duración."""
        assert self._storage is not None
        tenant = await self.get_tenant(tenant_id)
        if content_type not in ALLOWED_LOGO_CONTENT_TYPES:
            raise UnsupportedFileTypeError(content_type, ALLOWED_LOGO_CONTENT_TYPES)
        if len(data) > MAX_LOGO_BYTES:
            raise FileTooLargeError(len(data), MAX_LOGO_BYTES)
        validate_file_signature(content_type, data)

        extension = "png" if content_type == "image/png" else "jpg"
        object_key = f"tenant-logos/{tenant_id}/{uuid4()}.{extension}"
        await self._storage.put_object(object_key, data, content_type)
        tenant.logo_url = await self._storage.presigned_get_url(
            object_key, filename=f"logo.{extension}", expires_minutes=LOGO_URL_EXPIRES_MINUTES
        )
        return tenant
