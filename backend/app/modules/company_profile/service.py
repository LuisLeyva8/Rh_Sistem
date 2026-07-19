from __future__ import annotations

from uuid import UUID, uuid4

import nh3

from app.core.exceptions import ConflictError
from app.core.storage import StoragePort
from app.core.uploads import validate_file_signature
from app.modules.company_profile.models import TenantPublicProfile
from app.modules.company_profile.repository import CompanyProfileRepository
from app.modules.company_profile.schemas import CompanyProfileRead, CompanyProfileUpdate
from app.modules.documents.exceptions import FileTooLargeError, UnsupportedFileTypeError
from app.modules.tenants.exceptions import TenantNotFoundError
from app.modules.tenants.models import Tenant
from app.modules.tenants.repository import TenantRepository
from app.modules.users.models import AppUser

MAX_IMAGE_BYTES = 5 * 1024 * 1024  # 5 MB, mismo límite que el logo del tenant
ALLOWED_IMAGE_CONTENT_TYPES = ["image/png", "image/jpeg"]

# Whitelist deliberadamente austera: el HTML lo escribe el tenant_admin y lo
# sirve `/empresas/{slug}` a cualquier visitante — sin <script>/<style>/on*/
# iframes no hay superficie de XSS almacenado aunque el autor sea malicioso.
_ALLOWED_TAGS = {
    "a", "b", "strong", "i", "em", "u", "p", "br", "hr", "div", "span",
    "h1", "h2", "h3", "h4", "h5", "h6", "ul", "ol", "li", "img", "table",
    "thead", "tbody", "tr", "td", "th", "blockquote", "figure", "figcaption",
}
_ALLOWED_ATTRIBUTES = {
    "a": {"href", "title", "target"},
    "img": {"src", "alt", "width", "height"},
    "*": {"class", "style"},
}


def sanitize_html(html: str) -> str:
    return nh3.clean(
        html,
        tags=_ALLOWED_TAGS,
        attributes=_ALLOWED_ATTRIBUTES,
        link_rel="noopener noreferrer nofollow",
    )


class CompanyProfileService:
    def __init__(
        self,
        profiles: CompanyProfileRepository,
        tenants: TenantRepository,
        storage: StoragePort | None = None,
    ) -> None:
        self._profiles = profiles
        self._tenants = tenants
        self._storage = storage

    async def _get_or_create(self, tenant_id: UUID) -> TenantPublicProfile:
        profile = await self._profiles.get(tenant_id)
        if profile is None:
            profile = await self._profiles.add(TenantPublicProfile(tenant_id=tenant_id))
        return profile

    async def _get_tenant(self, tenant_id: UUID) -> Tenant:
        tenant = await self._tenants.get(tenant_id)
        if tenant is None:
            raise TenantNotFoundError()
        return tenant

    async def get(self, tenant_id: UUID) -> CompanyProfileRead:
        tenant = await self._get_tenant(tenant_id)
        profile = await self._get_or_create(tenant_id)
        return _to_read(tenant, profile)

    async def update(
        self, tenant_id: UUID, actor: AppUser, data: CompanyProfileUpdate
    ) -> CompanyProfileRead:
        tenant = await self._get_tenant(tenant_id)
        profile = await self._get_or_create(tenant_id)

        if data.slug is not None and data.slug != tenant.slug:
            existing = await self._tenants.get_by_slug(data.slug)
            if existing is not None and existing.id != tenant_id:
                raise ConflictError("Slug already in use")
            tenant.slug = data.slug

        changes = data.model_dump(exclude_unset=True, exclude={"slug"})
        if changes.get("html_content"):
            changes["html_content"] = sanitize_html(changes["html_content"])
        for field, value in changes.items():
            setattr(profile, field, value)
        profile.updated_by = actor.id
        return _to_read(tenant, profile)

    async def upload_image(self, tenant_id: UUID, *, content_type: str, data: bytes) -> str:
        """Sube una imagen para un bloque del editor (mismo bucket público que
        los logos: el contenido del perfil se sirve sin auth en /empresas/{slug})."""
        assert self._storage is not None
        if content_type not in ALLOWED_IMAGE_CONTENT_TYPES:
            raise UnsupportedFileTypeError(content_type, ALLOWED_IMAGE_CONTENT_TYPES)
        if len(data) > MAX_IMAGE_BYTES:
            raise FileTooLargeError(len(data), MAX_IMAGE_BYTES)
        validate_file_signature(content_type, data)

        extension = "png" if content_type == "image/png" else "jpg"
        object_key = f"profile-images/{tenant_id}/{uuid4()}.{extension}"
        await self._storage.put_object(object_key, data, content_type)
        return await self._storage.public_url(object_key)


def _to_read(tenant: Tenant, profile: TenantPublicProfile) -> CompanyProfileRead:
    return CompanyProfileRead(
        slug=tenant.slug,
        company_name=tenant.name,
        logo_url=tenant.logo_url,
        is_published=profile.is_published,
        accepts_public_applications=profile.accepts_public_applications,
        mode=profile.mode,
        html_content=profile.html_content,
        blocks=profile.blocks,
    )
