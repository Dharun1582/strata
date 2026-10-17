from __future__ import annotations

import uuid

from sqlalchemy import case, delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Album, AlbumItem, MediaItem, MediaKind, User


class AlbumRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get(self, user_id: uuid.UUID, album_id: uuid.UUID) -> Album | None:
        return await self.session.scalar(
            select(Album).where(Album.id == album_id, Album.user_id == user_id)
        )

    async def list_with_stats(
        self, user_id: uuid.UUID
    ) -> list[tuple[Album, int, MediaItem | None]]:
        """Each album with its item count and cover (explicit cover, else newest photo)."""
        albums = list(
            await self.session.scalars(
                select(Album).where(Album.user_id == user_id).order_by(Album.created_at.desc())
            )
        )
        if not albums:
            return []
        ids = [a.id for a in albums]

        counts = dict(
            (
                await self.session.execute(
                    select(AlbumItem.album_id, func.count())
                    .where(AlbumItem.album_id.in_(ids))
                    .group_by(AlbumItem.album_id)
                )
            ).all()
        )

        newest = (
            select(
                AlbumItem.album_id,
                MediaItem.id.label("media_id"),
                func.row_number()
                .over(
                    partition_by=AlbumItem.album_id,
                    # Prefer photos: a video file can't be shown as a banner.
                    order_by=(
                        case((MediaItem.kind == MediaKind.IMAGE, 0), else_=1),
                        MediaItem.sort_at.desc(),
                    ),
                )
                .label("rn"),
            )
            .join(MediaItem, MediaItem.id == AlbumItem.media_id)
            .where(AlbumItem.album_id.in_(ids))
            .subquery()
        )
        newest_map = dict(
            (
                await self.session.execute(
                    select(newest.c.album_id, newest.c.media_id).where(newest.c.rn == 1)
                )
            ).all()
        )

        cover_ids = {a.cover_media_id or newest_map.get(a.id) for a in albums} - {None}
        covers = {
            m.id: m
            for m in await self.session.scalars(
                select(MediaItem).where(MediaItem.id.in_(cover_ids))
            )
        }
        return [
            (a, counts.get(a.id, 0), covers.get(a.cover_media_id or newest_map.get(a.id)))
            for a in albums
        ]

    async def create(self, user_id: uuid.UUID, name: str) -> Album:
        album = Album(user_id=user_id, name=name)
        self.session.add(album)
        await self.session.flush()
        await self.session.refresh(album)
        return album

    async def delete(self, album: Album) -> None:
        await self.session.delete(album)

    async def add_items(self, album_id: uuid.UUID, media_ids: list[uuid.UUID]) -> None:
        if not media_ids:
            return
        await self.session.execute(
            insert(AlbumItem)
            .values([{"album_id": album_id, "media_id": m} for m in media_ids])
            .on_conflict_do_nothing()
        )

    async def remove_items(self, album_id: uuid.UUID, media_ids: list[uuid.UUID]) -> None:
        await self.session.execute(
            delete(AlbumItem).where(
                AlbumItem.album_id == album_id, AlbumItem.media_id.in_(media_ids)
            )
        )

    async def delete_all(self, user_id: uuid.UUID) -> None:
        await self.session.execute(delete(Album).where(Album.user_id == user_id))

    async def slug_taken(self, user_id: uuid.UUID, slug: str, *, exclude: uuid.UUID) -> bool:
        found = await self.session.scalar(
            select(Album.id).where(
                Album.user_id == user_id, Album.slug == slug, Album.id != exclude
            )
        )
        return found is not None

    async def get_published(self, username: str, slug: str) -> tuple[Album, User] | None:
        row = (
            await self.session.execute(
                select(Album, User)
                .join(User, User.id == Album.user_id)
                .where(
                    User.username == username, Album.slug == slug, Album.published_at.is_not(None)
                )
            )
        ).first()
        return (row[0], row[1]) if row else None
