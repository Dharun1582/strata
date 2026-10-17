"""Anonymous, read-only endpoints for published albums."""

import uuid
from datetime import datetime

from fastapi import APIRouter, HTTPException, Query, Request, Response, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from app.api.deps import DbSession, RegistryDep, SettingsDep
from app.core.ratelimit import RateLimiter
from app.core.security import create_share_token, share_access_cookie, share_token_valid
from app.db.models import Album, MediaKind, User
from app.services.albums import AlbumNotFound, AlbumService, PublicAlbumService
from app.services.media import MediaError, MediaService, MediaView
from app.services.storage import StorageNotConnected, StorageService

router = APIRouter(prefix="/public", tags=["public"])

# 10 password attempts per minute per visitor per album.
_unlock_limiter = RateLimiter(limit=10, window_seconds=60)
_ACCESS_DAYS = 30


class PublicOwner(BaseModel):
    username: str
    display_name: str | None


class PublicItem(BaseModel):
    id: uuid.UUID
    kind: MediaKind
    width: int | None
    height: int | None
    url: str
    thumb_url: str | None
    preview_url: str | None
    # Only when the owner allows downloads.
    download_url: str | None = None


class PublicAlbum(BaseModel):
    id: uuid.UUID
    title: str
    description: str | None
    owner: PublicOwner
    published_at: datetime | None
    item_count: int
    allow_downloads: bool
    cover: PublicItem | None
    items: list[PublicItem]
    next_cursor: str | None


class UnlockIn(BaseModel):
    password: str = Field(min_length=1, max_length=128)


def _item(v: MediaView, media: MediaService, downloads: bool) -> PublicItem:
    i = v.item
    return PublicItem(
        id=i.id,
        kind=i.kind,
        width=i.width,
        height=i.height,
        url=v.url,
        thumb_url=v.thumb_url,
        preview_url=v.preview_url,
        download_url=media.download_url(i) if downloads else None,
    )


async def _find(db, username: str, slug: str) -> tuple[Album, User]:
    try:
        return await PublicAlbumService(db).find(username, slug)
    except AlbumNotFound:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Album not found") from None


@router.get("/albums/{username}/{slug}", response_model=PublicAlbum)
async def get_published_album(
    username: str,
    slug: str,
    request: Request,
    response: Response,
    db: DbSession,
    settings: SettingsDep,
    registry: RegistryDep,
    cursor: str | None = None,
    limit: int = Query(60, ge=1, le=120),
):
    """The album's current photos, newest first, paginated with `cursor`."""
    album, owner = await _find(db, username, slug)

    if album.password_hash and not share_token_valid(
        request.cookies.get(share_access_cookie(album.id)),
        album.id,
        album.password_version,
        secret=settings.session_secret,
    ):
        return JSONResponse(
            {"detail": "password_required", "title": album.name, "owner": owner.username},
            status_code=status.HTTP_401_UNAUTHORIZED,
            headers={"Cache-Control": "no-store"},
        )

    try:
        storage = await StorageService(db, registry, settings).provider_for(owner)
    except StorageNotConnected:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Album unavailable") from None
    media = MediaService(db, storage, settings)
    try:
        views, next_cursor = await media.list(owner, cursor=cursor, limit=limit, album_id=album.id)
    except MediaError:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Invalid cursor") from None
    summary = await AlbumService(db, media).get(owner, album.id)

    # Always revalidate, so new photos, unpublishing and password changes apply at once.
    # The images themselves are cached by the browser for a long time.
    response.headers["Cache-Control"] = "private, no-cache"
    return PublicAlbum(
        id=album.id,
        title=album.name,
        description=album.description,
        owner=PublicOwner(username=owner.username or "", display_name=owner.display_name),
        published_at=album.published_at,
        item_count=summary.item_count,
        allow_downloads=album.allow_downloads,
        cover=_item(summary.cover, media, album.allow_downloads) if summary.cover else None,
        items=[_item(v, media, album.allow_downloads) for v in views],
        next_cursor=next_cursor,
    )


@router.post("/albums/{username}/{slug}/unlock", status_code=status.HTTP_204_NO_CONTENT)
async def unlock_album(
    username: str, slug: str, body: UnlockIn, request: Request, db: DbSession, settings: SettingsDep
):
    album, _ = await _find(db, username, slug)
    client = request.client.host if request.client else "unknown"
    if not _unlock_limiter.allow(f"{client}:{album.id}"):
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS, "Too many attempts. Try again in a minute."
        )
    if not await PublicAlbumService.check_password(album, body.password):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Wrong password")

    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    response.set_cookie(
        share_access_cookie(album.id),
        create_share_token(
            album.id, album.password_version, secret=settings.session_secret, ttl_days=_ACCESS_DAYS
        ),
        max_age=_ACCESS_DAYS * 86400,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path="/api/public",
    )
    return response
