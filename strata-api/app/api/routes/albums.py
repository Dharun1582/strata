import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.deps import DbSession, MediaServiceDep, OnboardedUser
from app.api.schemas import (
    AlbumIn,
    AlbumOut,
    AlbumUpdateIn,
    IdsIn,
    MediaOut,
    MediaPage,
    PasswordIn,
    PublishIn,
    SlugCheck,
)
from app.db.models import User
from app.services.albums import AlbumError, AlbumNotFound, AlbumService
from app.services.media import MediaError

router = APIRouter(prefix="/albums", tags=["albums"])


def album_service(db: DbSession, media: MediaServiceDep) -> AlbumService:
    return AlbumService(db, media)


Albums = Annotated[AlbumService, Depends(album_service)]


def _not_found():
    return HTTPException(status.HTTP_404_NOT_FOUND, "Album not found")


async def _out(albums: AlbumService, user: User, album_id: uuid.UUID) -> AlbumOut:
    return AlbumOut.from_view(await albums.get(user, album_id), user.username)


@router.get("", response_model=list[AlbumOut])
async def list_albums(user: OnboardedUser, albums: Albums):
    return [AlbumOut.from_view(v, user.username) for v in await albums.list(user)]


@router.post("", response_model=AlbumOut, status_code=status.HTTP_201_CREATED)
async def create_album(body: AlbumIn, user: OnboardedUser, albums: Albums):
    album = await albums.create(user, body.name, body.media_ids)
    return await _out(albums, user, album.id)


@router.get("/{album_id}", response_model=AlbumOut)
async def get_album(album_id: uuid.UUID, user: OnboardedUser, albums: Albums):
    try:
        return await _out(albums, user, album_id)
    except AlbumNotFound:
        raise _not_found() from None


@router.get("/{album_id}/media", response_model=MediaPage)
async def album_media(
    album_id: uuid.UUID,
    user: OnboardedUser,
    albums: Albums,
    media: MediaServiceDep,
    cursor: str | None = None,
    limit: int = Query(60, ge=1, le=200),
):
    try:
        await albums.get(user, album_id)
        views, next_cursor = await media.list(user, cursor=cursor, limit=limit, album_id=album_id)
    except AlbumNotFound:
        raise _not_found() from None
    except MediaError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from None
    return MediaPage(items=[MediaOut.from_view(v) for v in views], next_cursor=next_cursor)


@router.patch("/{album_id}", response_model=AlbumOut)
async def update_album(
    album_id: uuid.UUID, body: AlbumUpdateIn, user: OnboardedUser, albums: Albums
):
    """Rename, describe, set the cover photo or allow downloads. Send only what changes."""
    fields = body.model_dump(exclude_unset=True)
    try:
        await albums.update(user, album_id, **fields)
        return await _out(albums, user, album_id)
    except AlbumNotFound:
        raise _not_found() from None
    except AlbumError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from None


@router.delete("/{album_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_album(album_id: uuid.UUID, user: OnboardedUser, albums: Albums):
    try:
        await albums.delete(user, album_id)
    except AlbumNotFound:
        raise _not_found() from None


@router.post("/{album_id}/items", status_code=status.HTTP_204_NO_CONTENT)
async def add_items(album_id: uuid.UUID, body: IdsIn, user: OnboardedUser, albums: Albums):
    try:
        await albums.add_items(user, album_id, body.ids)
    except AlbumNotFound:
        raise _not_found() from None


@router.post("/{album_id}/items/remove", status_code=status.HTTP_204_NO_CONTENT)
async def remove_items(album_id: uuid.UUID, body: IdsIn, user: OnboardedUser, albums: Albums):
    try:
        await albums.remove_items(user, album_id, body.ids)
    except AlbumNotFound:
        raise _not_found() from None


# --- publishing ------------------------------------------------------------------


@router.get("/{album_id}/slug-available", response_model=SlugCheck)
async def slug_available(album_id: uuid.UUID, slug: str, user: OnboardedUser, albums: Albums):
    try:
        await albums.get(user, album_id)
        return SlugCheck(slug=await albums.slug_available(user, album_id, slug), available=True)
    except AlbumNotFound:
        raise _not_found() from None
    except AlbumError as exc:
        return SlugCheck(slug=slug, available=False, reason=str(exc))


@router.post("/{album_id}/publish", response_model=AlbumOut)
async def publish(album_id: uuid.UUID, body: PublishIn, user: OnboardedUser, albums: Albums):
    """Make the album viewable at /@username/<slug>. It always shows the album's current photos."""
    try:
        await albums.publish(user, album_id, body.slug)
        return await _out(albums, user, album_id)
    except AlbumNotFound:
        raise _not_found() from None
    except AlbumError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from None


@router.post("/{album_id}/unpublish", response_model=AlbumOut)
async def unpublish(album_id: uuid.UUID, user: OnboardedUser, albums: Albums):
    try:
        await albums.unpublish(user, album_id)
        return await _out(albums, user, album_id)
    except AlbumNotFound:
        raise _not_found() from None


@router.put("/{album_id}/password", response_model=AlbumOut)
async def set_password(album_id: uuid.UUID, body: PasswordIn, user: OnboardedUser, albums: Albums):
    """Set, change or remove (password: null) the viewing password."""
    try:
        await albums.set_password(user, album_id, body.password)
        return await _out(albums, user, album_id)
    except AlbumNotFound:
        raise _not_found() from None
    except AlbumError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from None
