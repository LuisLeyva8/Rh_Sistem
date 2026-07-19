from typing import Any

from pydantic import BaseModel, Field

from app.modules.company_profile.models import ProfileMode
from app.modules.tenants.schemas import SLUG_PATTERN

MAX_HTML_LENGTH = 200_000
MAX_BLOCKS = 200


class CompanyProfileRead(BaseModel):
    slug: str
    company_name: str
    logo_url: str | None
    is_published: bool
    accepts_public_applications: bool
    mode: ProfileMode
    html_content: str | None
    blocks: list[dict[str, Any]]


class ProfileImageUploadRead(BaseModel):
    url: str


class CompanyProfileUpdate(BaseModel):
    slug: str | None = Field(default=None, min_length=3, max_length=80, pattern=SLUG_PATTERN)
    is_published: bool | None = None
    accepts_public_applications: bool | None = None
    mode: ProfileMode | None = None
    html_content: str | None = Field(default=None, max_length=MAX_HTML_LENGTH)
    blocks: list[dict[str, Any]] | None = Field(default=None, max_length=MAX_BLOCKS)
