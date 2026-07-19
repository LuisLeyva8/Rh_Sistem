from uuid import UUID, uuid4

from sqlalchemy.exc import IntegrityError

from app.core.exceptions import ConflictError
from app.core.pagination import PageParams
from app.core.slugify import slugify
from app.core.storage import StoragePort
from app.core.uploads import validate_file_signature
from app.modules.documents.exceptions import FileTooLargeError, UnsupportedFileTypeError
from app.modules.tenants.exceptions import PlanNotFoundError, TenantNotFoundError
from app.modules.tenants.models import SubscriptionPlan, Tenant
from app.modules.tenants.repository import PlanRepository, TenantRepository
from app.modules.tenants.schemas import (
    PlanCreate,
    PlanUpdate,
    TenantAppearanceUpdate,
    TenantCreate,
    TenantUpdate,
)

MAX_LOGO_BYTES = 5 * 1024 * 1024  # 5 MB
ALLOWED_LOGO_CONTENT_TYPES = ["image/png", "image/jpeg"]


class TenantService:
    """Gestión de planes y empresas (Super Administrador) +
    autoservicio de apariencia (tenant_admin)."""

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
        payload = data.model_dump()
        payload["slug"] = await self._unique_slug(data.slug or data.name)
        tenant = Tenant(**payload)
        try:
            return await self._tenants.add(tenant)
        except IntegrityError as exc:
            raise ConflictError("Tenant name already exists") from exc

    async def _unique_slug(self, seed: str) -> str:
        """Slugifica `seed`; si ya existe, añade un sufijo corto hasta encontrar
        uno libre (colisión esperable con nombres de empresa parecidos)."""
        base = slugify(seed)
        candidate = base
        suffix = 1
        while await self._tenants.get_by_slug(candidate) is not None:
            suffix += 1
            candidate = f"{base}-{suffix}"
        return candidate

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

    async def update_appearance(self, tenant_id: UUID, data: TenantAppearanceUpdate) -> Tenant:
        """Autoservicio del tenant_admin: solo color/estilo, nunca plan/status."""
        tenant = await self.get_tenant(tenant_id)
        for field, value in data.model_dump(exclude_unset=True).items():
            setattr(tenant, field, value)
        return tenant

    async def upload_logo(
        self,
        tenant_id: UUID,
        *,
        content_type: str,
        data: bytes,
    ) -> Tenant:
        """Sube el logo al bucket público de logos y actualiza `logo_url` con
        una URL directa (sin firma, no expira — se reusa en portal y correos)."""
        assert self._storage is not None
        tenant = await self.get_tenant(tenant_id)
        if content_type not in ALLOWED_LOGO_CONTENT_TYPES:
            raise UnsupportedFileTypeError(content_type, ALLOWED_LOGO_CONTENT_TYPES)
        if len(data) > MAX_LOGO_BYTES:
            raise FileTooLargeError(len(data), MAX_LOGO_BYTES)
        validate_file_signature(content_type, data)

        extension = "png" if content_type == "image/png" else "jpg"
        object_key = f"{tenant_id}/{uuid4()}.{extension}"
        await self._storage.put_object(object_key, data, content_type)
        tenant.logo_url = await self._storage.public_url(object_key)
        return tenant
