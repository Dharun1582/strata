"""Maps each `StorageBackend` enum value to the adapter that handles it."""

from __future__ import annotations

from functools import lru_cache

from app.core.config import get_settings
from app.core.crypto import AesGcmCipher, SecretCipher
from app.db.models import StorageBackend
from app.storage.base import StorageBackendAdapter
from app.storage.s3.adapter import S3BackendAdapter


class StorageRegistry:
    def __init__(self) -> None:
        self._adapters: dict[StorageBackend, StorageBackendAdapter] = {}

    def register(self, adapter: StorageBackendAdapter) -> None:
        self._adapters[adapter.backend] = adapter

    def get(self, backend: StorageBackend) -> StorageBackendAdapter:
        try:
            return self._adapters[backend]
        except KeyError:
            raise LookupError(f"No storage adapter registered for '{backend.value}'") from None

    @property
    def backends(self) -> list[StorageBackend]:
        return list(self._adapters)

    @property
    def adapters(self) -> list[StorageBackendAdapter]:
        return list(self._adapters.values())


@lru_cache
def get_cipher() -> SecretCipher:
    return AesGcmCipher.from_config(get_settings().credentials_encryption_keys)


@lru_cache
def get_storage_registry() -> StorageRegistry:
    registry = StorageRegistry()
    registry.register(S3BackendAdapter(get_cipher()))
    # registry.register(GcsBackendAdapter(get_cipher()))  # future backends go here
    return registry
