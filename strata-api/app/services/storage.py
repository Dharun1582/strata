from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.db.models import StorageBackend, User
from app.repositories.albums import AlbumRepository
from app.repositories.media import MediaRepository
from app.storage.base import StorageProvider, StorageSummary
from app.storage.endpoint_guard import check_endpoint
from app.storage.registry import StorageRegistry
from app.storage.s3.adapter import S3BackendAdapter, S3ConnectionInput


class StorageNotConnected(Exception):
    pass


class StorageService:
    def __init__(self, session: AsyncSession, registry: StorageRegistry, settings: Settings):
        self.session = session
        self.registry = registry
        self.settings = settings

    async def provider_for(self, user: User) -> StorageProvider:
        if user.storage_backend is None:
            raise StorageNotConnected()
        provider = await self.registry.get(user.storage_backend).load_provider(
            self.session, user.id
        )
        if provider is None:
            raise StorageNotConnected()
        return provider

    async def summary(self, user: User) -> StorageSummary | None:
        if user.storage_backend is None:
            return None
        return await self.registry.get(user.storage_backend).summary(self.session, user.id)

    async def connect_s3(self, user: User, data: S3ConnectionInput) -> bool:
        """Verify, encrypt and save S3 credentials. Returns whether bucket CORS was set.

        Raises StorageError (with a user-safe message) if the credentials don't work.
        """
        if data.endpoint_url:
            data.endpoint_url = check_endpoint(
                data.endpoint_url, allow_private=self.settings.allow_private_storage_endpoints
            )
        adapter = self.registry.get(StorageBackend.S3)
        assert isinstance(adapter, S3BackendAdapter)
        provider = adapter.build_provider(data.to_config())
        await provider.verify()
        cors_ok = await provider.ensure_browser_access([self.settings.frontend_url])

        previous = await self.summary(user)
        switching_bucket = previous is not None and (
            previous.backend != StorageBackend.S3
            or previous.details.get("bucket") != data.bucket
            or previous.details.get("endpoint_url") != data.endpoint_url
        )
        if switching_bucket:
            await self._forget_library(user)
            if previous.backend != StorageBackend.S3:
                await self.registry.get(previous.backend).delete_config(self.session, user.id)

        await adapter.save(self.session, user.id, data)
        user.storage_backend = StorageBackend.S3
        await self.session.commit()
        return cors_ok

    async def disconnect(self, user: User) -> None:
        """Remove stored credentials and Strata's metadata. Files in the bucket are untouched."""
        if user.storage_backend is not None:
            await self.registry.get(user.storage_backend).delete_config(self.session, user.id)
        await self._forget_library(user)
        user.storage_backend = None
        await self.session.commit()

    async def _forget_library(self, user: User) -> None:
        await AlbumRepository(self.session).delete_all(user.id)
        await MediaRepository(self.session).delete_all(user.id)
