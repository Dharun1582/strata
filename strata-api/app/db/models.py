"""SQLAlchemy models.

These mirror supabase/migrations/*.sql, which is the source of truth for the schema.
Change the SQL first, then update these to match.
"""

import enum
import uuid
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    LargeBinary,
    SmallInteger,
    Text,
    func,
)
from sqlalchemy import Enum as SAEnum
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    # Fetch server-generated values (ids, timestamps) with RETURNING, so objects
    # are complete after a flush and never lazy-load under asyncio.
    __mapper_args__ = {"eager_defaults": True}


class StorageBackend(enum.StrEnum):
    S3 = "s3"


class AuthProvider(enum.StrEnum):
    GOOGLE = "google"


class MediaKind(enum.StrEnum):
    IMAGE = "image"
    VIDEO = "video"
    OTHER = "other"


class UploadStatus(enum.StrEnum):
    PENDING = "pending"
    READY = "ready"


class DerivativeStatus(enum.StrEnum):
    PENDING = "pending"
    READY = "ready"
    FAILED = "failed"
    UNSUPPORTED = "unsupported"


def _pg_enum(enum_cls: type[enum.Enum], name: str) -> SAEnum:
    return SAEnum(
        enum_cls,
        name=name,
        create_type=False,
        values_callable=lambda e: [m.value for m in e],
    )


def _uuid_pk() -> Mapped[uuid.UUID]:
    return mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid()
    )


def _created_at() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), server_default=func.now())


def _updated_at() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = _uuid_pk()
    email: Mapped[str] = mapped_column(Text)
    username: Mapped[str | None] = mapped_column(Text)
    display_name: Mapped[str | None] = mapped_column(Text)
    avatar_url: Mapped[str | None] = mapped_column(Text)
    storage_backend: Mapped[StorageBackend | None] = mapped_column(
        _pg_enum(StorageBackend, "storage_backend")
    )
    created_at: Mapped[datetime] = _created_at()
    updated_at: Mapped[datetime] = _updated_at()


class UserIdentity(Base):
    __tablename__ = "user_identities"

    id: Mapped[uuid.UUID] = _uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    provider: Mapped[AuthProvider] = mapped_column(_pg_enum(AuthProvider, "auth_provider"))
    provider_subject: Mapped[str] = mapped_column(Text)
    email: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = _created_at()
    last_login_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class S3Credentials(Base):
    __tablename__ = "s3_credentials"

    id: Mapped[uuid.UUID] = _uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    endpoint_url: Mapped[str | None] = mapped_column(Text)
    region: Mapped[str] = mapped_column(Text, default="us-east-1")
    bucket: Mapped[str] = mapped_column(Text)
    force_path_style: Mapped[bool] = mapped_column(Boolean, default=False)
    access_key_id_enc: Mapped[bytes] = mapped_column(LargeBinary)
    secret_access_key_enc: Mapped[bytes] = mapped_column(LargeBinary)
    access_key_hint: Mapped[str] = mapped_column(Text)
    key_version: Mapped[int] = mapped_column(SmallInteger, default=1)
    created_at: Mapped[datetime] = _created_at()
    updated_at: Mapped[datetime] = _updated_at()


class MediaItem(Base):
    __tablename__ = "media_items"

    id: Mapped[uuid.UUID] = _uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    object_key: Mapped[str] = mapped_column(Text)
    filename: Mapped[str] = mapped_column(Text)
    content_type: Mapped[str] = mapped_column(Text)
    kind: Mapped[MediaKind] = mapped_column(_pg_enum(MediaKind, "media_kind"))
    size_bytes: Mapped[int] = mapped_column(BigInteger, default=0)
    width: Mapped[int | None] = mapped_column(Integer)
    height: Mapped[int | None] = mapped_column(Integer)
    taken_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    sort_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    status: Mapped[UploadStatus] = mapped_column(
        _pg_enum(UploadStatus, "upload_status"), default=UploadStatus.PENDING
    )
    thumb_key: Mapped[str | None] = mapped_column(Text)
    preview_key: Mapped[str | None] = mapped_column(Text)
    derivative_status: Mapped[DerivativeStatus] = mapped_column(
        _pg_enum(DerivativeStatus, "derivative_status"), default=DerivativeStatus.PENDING
    )
    created_at: Mapped[datetime] = _created_at()
    updated_at: Mapped[datetime] = _updated_at()


class Album(Base):
    __tablename__ = "albums"

    id: Mapped[uuid.UUID] = _uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(Text)
    cover_media_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("media_items.id", ondelete="SET NULL")
    )
    description: Mapped[str | None] = mapped_column(Text)
    slug: Mapped[str | None] = mapped_column(Text)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    password_hash: Mapped[str | None] = mapped_column(Text)
    password_version: Mapped[int] = mapped_column(Integer, default=0)
    allow_downloads: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = _created_at()
    updated_at: Mapped[datetime] = _updated_at()


class AlbumItem(Base):
    __tablename__ = "album_items"

    album_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("albums.id", ondelete="CASCADE"), primary_key=True
    )
    media_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("media_items.id", ondelete="CASCADE"), primary_key=True
    )
    added_at: Mapped[datetime] = _created_at()
