from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import and_, delete, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import AlbumItem, MediaItem, UploadStatus


class MediaRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get(self, user_id: uuid.UUID, media_id: uuid.UUID) -> MediaItem | None:
        return await self.session.scalar(
            select(MediaItem).where(MediaItem.id == media_id, MediaItem.user_id == user_id)
        )

    async def get_many(self, user_id: uuid.UUID, ids: list[uuid.UUID]) -> list[MediaItem]:
        if not ids:
            return []
        rows = await self.session.scalars(
            select(MediaItem).where(MediaItem.user_id == user_id, MediaItem.id.in_(ids))
        )
        return list(rows)

    async def list_page(
        self,
        user_id: uuid.UUID,
        *,
        limit: int,
        after: tuple[datetime, uuid.UUID] | None = None,
        album_id: uuid.UUID | None = None,
        query: str | None = None,
    ) -> list[MediaItem]:
        """Newest first, keyset-paginated on (sort_at, id)."""
        stmt = select(MediaItem).where(
            MediaItem.user_id == user_id, MediaItem.status == UploadStatus.READY
        )
        if query:
            escaped = query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            stmt = stmt.where(MediaItem.filename.ilike(f"%{escaped}%", escape="\\"))
        if album_id is not None:
            stmt = stmt.join(AlbumItem, AlbumItem.media_id == MediaItem.id).where(
                AlbumItem.album_id == album_id
            )
        if after is not None:
            sort_at, last_id = after
            stmt = stmt.where(
                or_(
                    MediaItem.sort_at < sort_at,
                    and_(MediaItem.sort_at == sort_at, MediaItem.id < last_id),
                )
            )
        stmt = stmt.order_by(MediaItem.sort_at.desc(), MediaItem.id.desc()).limit(limit)
        return list(await self.session.scalars(stmt))

    async def existing_keys(self, user_id: uuid.UUID) -> set[str]:
        rows = await self.session.scalars(
            select(MediaItem.object_key).where(MediaItem.user_id == user_id)
        )
        return set(rows)

    def add(self, item: MediaItem) -> None:
        self.session.add(item)

    async def delete_many(self, user_id: uuid.UUID, ids: list[uuid.UUID]) -> None:
        await self.session.execute(
            delete(MediaItem).where(MediaItem.user_id == user_id, MediaItem.id.in_(ids))
        )

    async def delete_all(self, user_id: uuid.UUID) -> None:
        await self.session.execute(delete(MediaItem).where(MediaItem.user_id == user_id))
