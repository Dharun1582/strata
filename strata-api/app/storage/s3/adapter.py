"""Loads and saves a user's S3 configuration, encrypting the secrets."""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.crypto import EncryptedValue, SecretCipher
from app.db.models import S3Credentials, StorageBackend
from app.storage.base import StorageBackendAdapter, StorageProvider, StorageSummary
from app.storage.s3.provider import S3Config, S3StorageProvider


def _context(user_id: uuid.UUID, field: str) -> str:
    # Bound into the ciphertext so it only decrypts for this user and column.
    return f"s3_credentials:{user_id}:{field}"


@dataclass
class S3ConnectionInput:
    bucket: str
    access_key_id: str
    secret_access_key: str
    region: str = "us-east-1"
    endpoint_url: str | None = None
    force_path_style: bool = False

    def to_config(self) -> S3Config:
        return S3Config(
            bucket=self.bucket,
            access_key_id=self.access_key_id,
            secret_access_key=self.secret_access_key,
            region=self.region,
            endpoint_url=self.endpoint_url,
            force_path_style=self.force_path_style,
        )


class S3BackendAdapter(StorageBackendAdapter):
    backend = StorageBackend.S3
    name = "Amazon S3"
    description = "Store your photos and videos in an S3 bucket in your own AWS account."

    def __init__(self, cipher: SecretCipher):
        self._cipher = cipher

    async def _get_row(self, session: AsyncSession, user_id: uuid.UUID) -> S3Credentials | None:
        return await session.scalar(select(S3Credentials).where(S3Credentials.user_id == user_id))

    def build_provider(self, config: S3Config) -> StorageProvider:
        return S3StorageProvider(config)

    async def load_provider(
        self, session: AsyncSession, user_id: uuid.UUID
    ) -> StorageProvider | None:
        row = await self._get_row(session, user_id)
        if row is None:
            return None
        access_key_id = self._cipher.decrypt(
            EncryptedValue(row.access_key_id_enc, row.key_version),
            context=_context(user_id, "access_key_id"),
        )
        secret = self._cipher.decrypt(
            EncryptedValue(row.secret_access_key_enc, row.key_version),
            context=_context(user_id, "secret_access_key"),
        )
        return self.build_provider(
            S3Config(
                bucket=row.bucket,
                access_key_id=access_key_id,
                secret_access_key=secret,
                region=row.region,
                endpoint_url=row.endpoint_url,
                force_path_style=row.force_path_style,
            )
        )

    async def save(
        self, session: AsyncSession, user_id: uuid.UUID, data: S3ConnectionInput
    ) -> None:
        """Encrypt and upsert. Caller commits."""
        key_id = self._cipher.encrypt(
            data.access_key_id, context=_context(user_id, "access_key_id")
        )
        secret = self._cipher.encrypt(
            data.secret_access_key, context=_context(user_id, "secret_access_key")
        )
        row = await self._get_row(session, user_id)
        if row is None:
            row = S3Credentials(user_id=user_id)
            session.add(row)
        row.bucket = data.bucket
        row.region = data.region
        row.endpoint_url = data.endpoint_url
        row.force_path_style = data.force_path_style
        row.access_key_id_enc = key_id.ciphertext
        row.secret_access_key_enc = secret.ciphertext
        row.key_version = key_id.key_version
        row.access_key_hint = data.access_key_id[-4:]

    async def summary(self, session: AsyncSession, user_id: uuid.UUID) -> StorageSummary | None:
        row = await self._get_row(session, user_id)
        if row is None:
            return None
        return StorageSummary(
            backend=self.backend,
            details={
                "bucket": row.bucket,
                "region": row.region,
                "endpoint_url": row.endpoint_url,
                "force_path_style": row.force_path_style,
                "access_key_hint": row.access_key_hint,
                "connected_at": row.updated_at.isoformat() if row.updated_at else None,
            },
        )

    async def delete_config(self, session: AsyncSession, user_id: uuid.UUID) -> None:
        await session.execute(delete(S3Credentials).where(S3Credentials.user_id == user_id))
