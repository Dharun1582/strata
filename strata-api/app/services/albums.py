from __future__ import annotations

import asyncio
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.passwords import hash_password, verify_password
from app.core.slugs import SlugError, normalise_slug
from app.db.models import Album, User
from app.repositories.albums import AlbumRepository
from app.repositories.media import MediaRepository
from app.services.media import MediaService, MediaView


class AlbumNotFound(Exception):
    pass


class AlbumError(Exception):
    """A user-facing validation problem."""


MIN_PASSWORD, MAX_PASSWORD = 4, 128
_UNSET = object()


@dataclass
class AlbumView:
    album: Album
    item_count: int
    cover: MediaView | None


class AlbumService:
    def __init__(self, session: AsyncSession, media: MediaService):
        self.session = session
        self.media = media
        self.repo = AlbumRepository(session)

    async def _get(self, user: User, album_id: uuid.UUID) -> Album:
        album = await self.repo.get(user.id, album_id)
        if album is None:
            raise AlbumNotFound()
        return album

    async def list(self, user: User) -> list[AlbumView]:
        rows = await self.repo.list_with_stats(user.id)
        return [
            AlbumView(album=a, item_count=n, cover=self.media.view(c) if c else None)
            for a, n, c in rows
        ]

    async def get(self, user: User, album_id: uuid.UUID) -> AlbumView:
        album = await self._get(user, album_id)
        for view in await self.list(user):
            if view.album.id == album.id:
                return view
        return AlbumView(album=album, item_count=0, cover=None)

    async def create(self, user: User, name: str, media_ids: list[uuid.UUID]) -> Album:
        album = await self.repo.create(user.id, name.strip())
        await self._add(user, album, media_ids)
        await self.session.commit()
        return album

    async def rename(self, user: User, album_id: uuid.UUID, name: str) -> Album:
        album = await self._get(user, album_id)
        album.name = name.strip()
        await self.session.commit()
        return album

    async def delete(self, user: User, album_id: uuid.UUID) -> None:
        album = await self._get(user, album_id)
        await self.repo.delete(album)
        await self.session.commit()

    async def add_items(self, user: User, album_id: uuid.UUID, media_ids: list[uuid.UUID]) -> None:
        album = await self._get(user, album_id)
        await self._add(user, album, media_ids)
        await self.session.commit()

    async def remove_items(
        self, user: User, album_id: uuid.UUID, media_ids: list[uuid.UUID]
    ) -> None:
        album = await self._get(user, album_id)
        await self.repo.remove_items(album.id, media_ids)
        await self.session.commit()

    async def _add(self, user: User, album: Album, media_ids: list[uuid.UUID]) -> None:
        # Only the user's own media can go into their albums.
        owned = await MediaRepository(self.session).get_many(user.id, media_ids)
        await self.repo.add_items(album.id, [m.id for m in owned])

    # --- details & publishing ---------------------------------------------------

    async def update(
        self,
        user: User,
        album_id: uuid.UUID,
        *,
        name: str | None = None,
        description: str | None | object = _UNSET,
        cover_media_id: uuid.UUID | None | object = _UNSET,
        allow_downloads: bool | None = None,
    ) -> Album:
        album = await self._get(user, album_id)
        if name is not None:
            album.name = name.strip()
        if description is not _UNSET:
            album.description = (description or "").strip() or None  # type: ignore[union-attr]
        if cover_media_id is not _UNSET:
            if cover_media_id is not None and not await MediaRepository(self.session).get(
                user.id,
                cover_media_id,  # type: ignore[arg-type]
            ):
                raise AlbumError("That photo isn't in your library")
            album.cover_media_id = cover_media_id  # type: ignore[assignment]
        if allow_downloads is not None:
            album.allow_downloads = allow_downloads
        await self.session.commit()
        return album

    async def slug_available(self, user: User, album_id: uuid.UUID, raw: str) -> str:
        """The normalised slug, or AlbumError if it's invalid or already used."""
        try:
            slug = normalise_slug(raw)
        except SlugError as exc:
            raise AlbumError(str(exc)) from None
        if await self.repo.slug_taken(user.id, slug, exclude=album_id):
            raise AlbumError("You already have an album at this link")
        return slug

    async def publish(self, user: User, album_id: uuid.UUID, raw_slug: str) -> Album:
        album = await self._get(user, album_id)
        album.slug = await self.slug_available(user, album.id, raw_slug)
        if album.published_at is None:
            album.published_at = datetime.now(UTC)
        try:
            await self.session.commit()
        except IntegrityError as exc:  # lost a race for the slug
            await self.session.rollback()
            raise AlbumError("You already have an album at this link") from exc
        return album

    async def unpublish(self, user: User, album_id: uuid.UUID) -> Album:
        album = await self._get(user, album_id)
        album.published_at = None
        await self.session.commit()
        return album

    async def set_password(self, user: User, album_id: uuid.UUID, password: str | None) -> Album:
        album = await self._get(user, album_id)
        if password is not None and not MIN_PASSWORD <= len(password) <= MAX_PASSWORD:
            raise AlbumError(f"Password must be {MIN_PASSWORD}–{MAX_PASSWORD} characters")
        album.password_hash = await asyncio.to_thread(hash_password, password) if password else None
        # Any change (set, change, remove) signs out everyone who unlocked the album.
        album.password_version += 1
        await self.session.commit()
        return album


class PublicAlbumService:
    """Read-only access to published albums, for anonymous visitors."""

    def __init__(self, session: AsyncSession):
        self.repo = AlbumRepository(session)

    async def find(self, username: str, slug: str) -> tuple[Album, User]:
        found = await self.repo.get_published(username.lower(), slug.lower())
        if found is None:
            raise AlbumNotFound()
        return found

    @staticmethod
    async def check_password(album: Album, password: str) -> bool:
        if not album.password_hash:
            return True
        return await asyncio.to_thread(verify_password, password, album.password_hash)
