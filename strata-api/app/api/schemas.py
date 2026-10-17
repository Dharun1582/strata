import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field, field_validator

from app.core.slugs import slugify
from app.db.models import DerivativeStatus, MediaKind, StorageBackend
from app.services.albums import AlbumView
from app.services.media import MediaView

# --- users ---------------------------------------------------------------------


class MeOut(BaseModel):
    id: uuid.UUID
    email: str
    username: str | None
    display_name: str | None
    avatar_url: str | None
    storage_backend: StorageBackend | None
    needs_onboarding: bool
    suggested_username: str | None = None


class UsernameIn(BaseModel):
    username: str = Field(min_length=1, max_length=64)


class UsernameAvailability(BaseModel):
    username: str
    available: bool
    reason: str | None = None


# --- storage -------------------------------------------------------------------


class S3ConnectIn(BaseModel):
    bucket: str = Field(min_length=3, max_length=63)
    access_key_id: str = Field(min_length=1, max_length=256)
    secret_access_key: str = Field(min_length=1, max_length=512)
    region: str = Field(default="us-east-1", max_length=64)
    endpoint_url: str | None = Field(default=None, max_length=512)
    force_path_style: bool = False

    @field_validator("bucket", "access_key_id", "secret_access_key", "region")
    @classmethod
    def _strip(cls, v: str) -> str:
        return v.strip()

    @field_validator("endpoint_url")
    @classmethod
    def _blank_to_none(cls, v: str | None) -> str | None:
        return v.strip() or None if v else None


class StorageOut(BaseModel):
    connected: bool
    backend: StorageBackend | None = None
    details: dict[str, Any] = {}
    available_backends: list[StorageBackend]


class StorageBackendOut(BaseModel):
    id: StorageBackend
    name: str
    description: str


class ConnectResult(StorageOut):
    cors_configured: bool


# --- media ---------------------------------------------------------------------


class MediaOut(BaseModel):
    id: uuid.UUID
    filename: str
    content_type: str
    kind: MediaKind
    size_bytes: int
    width: int | None
    height: int | None
    taken_at: datetime | None
    sort_at: datetime
    created_at: datetime
    derivative_status: DerivativeStatus
    url: str
    thumb_url: str | None
    preview_url: str | None

    @classmethod
    def from_view(cls, v: MediaView) -> "MediaOut":
        i = v.item
        return cls(
            id=i.id,
            filename=i.filename,
            content_type=i.content_type,
            kind=i.kind,
            size_bytes=i.size_bytes,
            width=i.width,
            height=i.height,
            taken_at=i.taken_at,
            sort_at=i.sort_at,
            created_at=i.created_at,
            derivative_status=i.derivative_status,
            url=v.url,
            thumb_url=v.thumb_url,
            preview_url=v.preview_url,
        )


class MediaPage(BaseModel):
    items: list[MediaOut]
    next_cursor: str | None


class UploadIn(BaseModel):
    filename: str = Field(min_length=1, max_length=512)
    content_type: str | None = Field(default=None, max_length=255)
    size_bytes: int = Field(ge=0)


class UploadOut(BaseModel):
    media_id: uuid.UUID
    upload_url: str
    method: str
    headers: dict[str, str]


class IdsIn(BaseModel):
    ids: list[uuid.UUID] = Field(min_length=1, max_length=1000)


class DownloadOut(BaseModel):
    url: str


class CountOut(BaseModel):
    count: int


# --- albums --------------------------------------------------------------------


class AlbumIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    media_ids: list[uuid.UUID] = Field(default_factory=list, max_length=1000)


class AlbumUpdateIn(BaseModel):
    """Only the fields you send are changed."""

    name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=500)
    cover_media_id: uuid.UUID | None = None
    allow_downloads: bool | None = None


class AlbumOut(BaseModel):
    id: uuid.UUID
    name: str
    description: str | None
    item_count: int
    cover_media_id: uuid.UUID | None
    cover_thumb_url: str | None
    created_at: datetime
    # publishing
    published: bool
    slug: str | None
    suggested_slug: str
    public_path: str | None
    has_password: bool
    allow_downloads: bool

    @classmethod
    def from_view(cls, v: AlbumView, username: str | None) -> "AlbumOut":
        a = v.album
        cover = v.cover.thumb_url or v.cover.preview_url if v.cover else None
        published = a.published_at is not None
        return cls(
            id=a.id,
            name=a.name,
            description=a.description,
            item_count=v.item_count,
            cover_media_id=a.cover_media_id,
            cover_thumb_url=cover,
            created_at=a.created_at,
            published=published,
            slug=a.slug,
            suggested_slug=a.slug or slugify(a.name),
            public_path=f"/@{username}/{a.slug}" if published and a.slug else None,
            has_password=a.password_hash is not None,
            allow_downloads=a.allow_downloads,
        )


class PublishIn(BaseModel):
    slug: str = Field(min_length=1, max_length=60)


class PasswordIn(BaseModel):
    # null removes the password
    password: str | None = Field(default=None, max_length=128)


class SlugCheck(BaseModel):
    slug: str
    available: bool
    reason: str | None = None
