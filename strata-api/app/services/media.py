from __future__ import annotations

import base64
import logging
import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.db.models import DerivativeStatus, MediaItem, MediaKind, UploadStatus, User
from app.media import types as mt
from app.media.processors import MediaProcessor
from app.repositories.media import MediaRepository
from app.storage.base import IMMUTABLE, PresignedRequest, StorageError, StorageProvider

log = logging.getLogger(__name__)


class MediaError(Exception):
    pass


class MediaNotFound(MediaError):
    pass


@dataclass
class MediaView:
    item: MediaItem
    url: str
    thumb_url: str | None
    preview_url: str | None


@dataclass
class UploadTicket:
    item: MediaItem
    upload: PresignedRequest


def encode_cursor(item: MediaItem) -> str:
    raw = f"{item.sort_at.isoformat()}|{item.id}"
    return base64.urlsafe_b64encode(raw.encode()).decode()


def decode_cursor(cursor: str) -> tuple[datetime, uuid.UUID]:
    try:
        sort_at, _, item_id = base64.urlsafe_b64decode(cursor.encode()).decode().partition("|")
        return datetime.fromisoformat(sort_at), uuid.UUID(item_id)
    except Exception as exc:
        raise MediaError("Invalid cursor") from exc


class MediaService:
    def __init__(self, session: AsyncSession, storage: StorageProvider, settings: Settings):
        self.session = session
        self.storage = storage
        self.settings = settings
        self.repo = MediaRepository(session)

    # --- reading --------------------------------------------------------------

    def view(self, item: MediaItem) -> MediaView:
        ttl = self.settings.presigned_url_ttl_seconds
        thumb = (
            self.storage.presign_download(item.thumb_key, expires_in=ttl)
            if item.thumb_key
            else None
        )
        preview = (
            self.storage.presign_download(item.preview_key, expires_in=ttl)
            if item.preview_key
            else None
        )
        return MediaView(
            item=item,
            url=self.storage.presign_download(item.object_key, expires_in=ttl),
            thumb_url=thumb,
            preview_url=preview,
        )

    async def list(
        self,
        user: User,
        *,
        cursor: str | None,
        limit: int,
        album_id: uuid.UUID | None = None,
        query: str | None = None,
    ) -> tuple[list[MediaView], str | None]:
        after = decode_cursor(cursor) if cursor else None
        items = await self.repo.list_page(
            user.id, limit=limit + 1, after=after, album_id=album_id, query=query
        )
        next_cursor = encode_cursor(items[limit - 1]) if len(items) > limit else None
        return [self.view(i) for i in items[:limit]], next_cursor

    async def get(self, user: User, media_id: uuid.UUID) -> MediaItem:
        item = await self.repo.get(user.id, media_id)
        if item is None:
            raise MediaNotFound()
        return item

    def download_url(self, item: MediaItem) -> str:
        return self.storage.presign_download(
            item.object_key,
            expires_in=self.settings.presigned_url_ttl_seconds,
            download_filename=item.filename,
        )

    # --- uploading ------------------------------------------------------------

    async def start_upload(
        self, user: User, *, filename: str, content_type: str | None, size_bytes: int
    ) -> UploadTicket:
        if size_bytes > self.settings.max_upload_bytes:
            raise MediaError("File is too large")
        ctype = mt.guess_content_type(filename, content_type)
        kind = mt.kind_for(ctype)
        if kind == MediaKind.OTHER:
            raise MediaError("Only photos and videos can be uploaded")
        now = datetime.now(UTC)
        item = MediaItem(
            user_id=user.id,
            object_key=mt.new_object_key(filename, now),
            filename=mt.safe_filename(filename),
            content_type=ctype,
            kind=kind,
            size_bytes=size_bytes,
            sort_at=now,
            status=UploadStatus.PENDING,
            derivative_status=DerivativeStatus.PENDING,
        )
        self.repo.add(item)
        await self.session.commit()
        upload = self.storage.presign_upload(
            item.object_key, content_type=ctype, expires_in=self.settings.presigned_url_ttl_seconds
        )
        return UploadTicket(item=item, upload=upload)

    async def complete_upload(self, user: User, media_id: uuid.UUID) -> MediaItem:
        item = await self.get(user, media_id)
        if item.status == UploadStatus.READY:
            return item
        info = await self.storage.head(item.object_key)
        if info is None:
            raise MediaError("The upload didn't reach your bucket")
        item.size_bytes = info.size
        item.status = UploadStatus.READY
        await self.session.commit()
        return item

    # --- deleting -------------------------------------------------------------

    async def delete(self, user: User, ids: list[uuid.UUID]) -> int:
        items = await self.repo.get_many(user.id, ids)
        if not items:
            return 0
        keys = [k for i in items for k in (i.object_key, i.thumb_key, i.preview_key) if k]
        await self.storage.delete(keys)
        await self.repo.delete_many(user.id, [i.id for i in items])
        await self.session.commit()
        return len(items)

    # --- importing what's already in the bucket -------------------------------

    async def import_existing(self, user: User) -> list[uuid.UUID]:
        known = await self.repo.existing_keys(user.id)
        new_ids: list[uuid.UUID] = []
        async for obj in self.storage.list_objects():
            if obj.key.startswith(mt.INTERNAL_PREFIX) or obj.key.endswith("/") or obj.key in known:
                continue
            ctype = mt.guess_content_type(obj.key)
            kind = mt.kind_for(ctype)
            if kind == MediaKind.OTHER:
                continue
            item = MediaItem(
                id=uuid.uuid4(),
                user_id=user.id,
                object_key=obj.key,
                filename=mt.safe_filename(obj.key),
                content_type=ctype,
                kind=kind,
                size_bytes=obj.size,
                sort_at=obj.last_modified or datetime.now(UTC),
                status=UploadStatus.READY,
                derivative_status=DerivativeStatus.PENDING,
            )
            self.repo.add(item)
            new_ids.append(item.id)
        await self.session.commit()
        return new_ids


class DerivativeService:
    """Generates thumbnails/previews and reads metadata for uploaded media."""

    def __init__(
        self, session: AsyncSession, storage: StorageProvider, processors: Sequence[MediaProcessor]
    ):
        self.session = session
        self.storage = storage
        self.processors = processors
        self.repo = MediaRepository(session)

    async def run(self, user_id: uuid.UUID, media_id: uuid.UUID) -> None:
        item = await self.repo.get(user_id, media_id)
        if item is None or item.status != UploadStatus.READY:
            return
        processor = next((p for p in self.processors if p.supports(item)), None)
        if processor is None:
            item.derivative_status = DerivativeStatus.UNSUPPORTED
            await self.session.commit()
            return
        try:
            result = await processor.process(item, self.storage)
            if result.thumbnail:
                item.thumb_key = mt.thumb_key(item.id)
                await self.storage.put_bytes(
                    item.thumb_key,
                    result.thumbnail,
                    content_type="image/webp",
                    cache_control=IMMUTABLE,
                )
            if result.preview:
                item.preview_key = mt.preview_key(item.id)
                await self.storage.put_bytes(
                    item.preview_key,
                    result.preview,
                    content_type="image/webp",
                    cache_control=IMMUTABLE,
                )
            item.width, item.height = result.width, result.height
            if result.taken_at:
                item.taken_at = result.taken_at
                item.sort_at = result.taken_at
            item.derivative_status = DerivativeStatus.READY
        except (StorageError, Exception) as exc:  # never let one bad file break the queue
            log.warning("Derivatives failed for %s: %s", media_id, exc)
            item.derivative_status = DerivativeStatus.FAILED
        await self.session.commit()
