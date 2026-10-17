"""The storage abstraction.

Everything above this layer (services, routes) talks to `StorageProvider` only.
Adding a new backend (GCS, Azure Blob, WebDAV, ...) means:

  1. implement `StorageProvider` for it,
  2. implement `StorageBackendAdapter` (how to load/save that backend's config),
  3. register the adapter in `app/storage/registry.py`,
  4. add the value to the `storage_backend` enum in a new migration.

No service or route needs to change.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from datetime import datetime
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    import uuid

    from sqlalchemy.ext.asyncio import AsyncSession

    from app.db.models import StorageBackend


# Every object Strata writes has a unique key and never changes, so browsers may
# keep it for a year. This is what makes repeat visits to a page fast.
IMMUTABLE = "public, max-age=31536000, immutable"


class StorageError(Exception):
    """A storage operation failed. `message` is safe to show to the user."""

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


class ObjectNotFound(StorageError):
    pass


@dataclass(frozen=True)
class ObjectInfo:
    key: str
    size: int
    content_type: str | None = None
    last_modified: datetime | None = None


@dataclass(frozen=True)
class PresignedRequest:
    url: str
    method: str = "PUT"
    headers: dict[str, str] = field(default_factory=dict)


class StorageProvider(ABC):
    """Object storage operations Strata needs. One instance per user's bucket.

    Presigning is pure computation, so it's synchronous. Everything that touches
    the network is async.
    """

    @abstractmethod
    def presign_upload(self, key: str, *, content_type: str, expires_in: int) -> PresignedRequest:
        """A URL the browser can upload the object to directly."""

    @abstractmethod
    def presign_download(
        self, key: str, *, expires_in: int, download_filename: str | None = None
    ) -> str:
        """A URL the browser can fetch the object from directly."""

    @abstractmethod
    async def head(self, key: str) -> ObjectInfo | None:
        """Object metadata, or None if it doesn't exist."""

    @abstractmethod
    async def get_bytes(self, key: str, *, max_bytes: int | None = None) -> bytes: ...

    @abstractmethod
    async def put_bytes(
        self, key: str, data: bytes, *, content_type: str, cache_control: str | None = None
    ) -> None: ...

    @abstractmethod
    async def delete(self, keys: list[str]) -> None: ...

    @abstractmethod
    def list_objects(self, prefix: str = "") -> AsyncIterator[ObjectInfo]: ...

    @abstractmethod
    async def verify(self) -> None:
        """Check the credentials can read, write and delete. Raise StorageError if not."""

    async def ensure_browser_access(self, origins: list[str]) -> bool:
        """Best-effort: allow browsers at `origins` to upload/download directly.

        Returns True if configured, False if the backend doesn't support it or the
        credentials lack permission (the user then has to configure it themselves).
        """
        return False


@dataclass(frozen=True)
class StorageSummary:
    """Non-secret description of a user's connected storage, safe to send to the UI."""

    backend: StorageBackend
    details: dict[str, Any]


class StorageBackendAdapter(ABC):
    """Knows how to persist and load one backend's configuration for a user."""

    backend: StorageBackend
    # Shown in the "choose your storage" list.
    name: str
    description: str

    @abstractmethod
    async def load_provider(
        self, session: AsyncSession, user_id: uuid.UUID
    ) -> StorageProvider | None:
        """Build a provider from the user's stored config, or None if not configured."""

    @abstractmethod
    async def summary(self, session: AsyncSession, user_id: uuid.UUID) -> StorageSummary | None: ...

    @abstractmethod
    async def delete_config(self, session: AsyncSession, user_id: uuid.UUID) -> None: ...
