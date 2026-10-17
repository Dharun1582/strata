import uuid

from fastapi import APIRouter, BackgroundTasks, HTTPException, Query, status

from app.api.deps import MediaServiceDep, OnboardedUser
from app.api.schemas import (
    CountOut,
    DownloadOut,
    IdsIn,
    MediaOut,
    MediaPage,
    UploadIn,
    UploadOut,
)
from app.db.models import DerivativeStatus
from app.services.jobs import generate_derivatives, missing_posters
from app.services.media import MediaError, MediaNotFound
from app.storage.base import StorageError

router = APIRouter(prefix="/media", tags=["media"])


def _bad_request(exc: Exception):
    msg = exc.message if isinstance(exc, StorageError) else str(exc)
    return HTTPException(status.HTTP_400_BAD_REQUEST, msg)


@router.get("", response_model=MediaPage)
async def list_media(
    user: OnboardedUser,
    service: MediaServiceDep,
    tasks: BackgroundTasks,
    cursor: str | None = None,
    limit: int = Query(60, ge=1, le=200),
    q: str | None = Query(None, max_length=100, description="Search by file name"),
    album_id: uuid.UUID | None = None,
):
    try:
        views, next_cursor = await service.list(
            user, cursor=cursor, limit=limit, album_id=album_id, query=(q or "").strip() or None
        )
    except MediaError as exc:
        raise _bad_request(exc) from None
    if retry := missing_posters([v.item for v in views]):
        # Videos uploaded before ffmpeg was available: make their thumbnails now.
        for v in views:
            if v.item.id in retry:
                v.item.derivative_status = DerivativeStatus.PENDING
        await service.session.commit()
        tasks.add_task(generate_derivatives, user.id, retry)
    return MediaPage(items=[MediaOut.from_view(v) for v in views], next_cursor=next_cursor)


@router.post("/uploads", response_model=UploadOut, status_code=status.HTTP_201_CREATED)
async def start_upload(body: UploadIn, user: OnboardedUser, service: MediaServiceDep):
    try:
        ticket = await service.start_upload(
            user, filename=body.filename, content_type=body.content_type, size_bytes=body.size_bytes
        )
    except MediaError as exc:
        raise _bad_request(exc) from None
    return UploadOut(
        media_id=ticket.item.id,
        upload_url=ticket.upload.url,
        method=ticket.upload.method,
        headers=ticket.upload.headers,
    )


@router.post("/{media_id}/complete", response_model=MediaOut)
async def complete_upload(
    media_id: uuid.UUID, user: OnboardedUser, service: MediaServiceDep, tasks: BackgroundTasks
):
    try:
        item = await service.complete_upload(user, media_id)
    except MediaNotFound:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not found") from None
    except (MediaError, StorageError) as exc:
        raise _bad_request(exc) from None
    tasks.add_task(generate_derivatives, user.id, [item.id])
    return MediaOut.from_view(service.view(item))


@router.get("/{media_id}", response_model=MediaOut)
async def get_media(media_id: uuid.UUID, user: OnboardedUser, service: MediaServiceDep):
    try:
        return MediaOut.from_view(service.view(await service.get(user, media_id)))
    except MediaNotFound:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not found") from None


@router.get("/{media_id}/download", response_model=DownloadOut)
async def download(media_id: uuid.UUID, user: OnboardedUser, service: MediaServiceDep):
    try:
        return DownloadOut(url=service.download_url(await service.get(user, media_id)))
    except MediaNotFound:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not found") from None


@router.post("/delete", response_model=CountOut)
async def delete_media(body: IdsIn, user: OnboardedUser, service: MediaServiceDep):
    try:
        return CountOut(count=await service.delete(user, body.ids))
    except StorageError as exc:
        raise _bad_request(exc) from None


@router.post("/sync", response_model=CountOut)
async def import_existing(user: OnboardedUser, service: MediaServiceDep, tasks: BackgroundTasks):
    """Register photos/videos that are already in the bucket."""
    try:
        new_ids = await service.import_existing(user)
    except StorageError as exc:
        raise _bad_request(exc) from None
    if new_ids:
        tasks.add_task(generate_derivatives, user.id, new_ids)
    return CountOut(count=len(new_ids))
