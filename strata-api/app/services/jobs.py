"""Background work that runs after a response is sent.

Uses FastAPI BackgroundTasks for now (in-process). If this grows, swap the body
of `enqueue_derivatives` for a real queue (arq, Celery, Cloud Tasks) — callers
won't change.
"""

import asyncio
import logging
import uuid

from app.core.config import get_settings
from app.db.models import DerivativeStatus, MediaItem, MediaKind, User
from app.db.session import get_sessionmaker
from app.media.processors import VideoProcessor, default_processors
from app.services.media import DerivativeService
from app.services.storage import StorageNotConnected, StorageService
from app.storage.registry import get_storage_registry

log = logging.getLogger(__name__)

# Image decoding is memory hungry; don't process too many at once per process.
_semaphore: asyncio.Semaphore | None = None


def _limit() -> asyncio.Semaphore:
    global _semaphore
    if _semaphore is None:
        _semaphore = asyncio.Semaphore(get_settings().derivative_concurrency)
    return _semaphore


_in_flight: set[uuid.UUID] = set()


def can_make_video_posters() -> bool:
    settings = get_settings()
    return any(
        isinstance(p, VideoProcessor) and p.ffmpeg
        for p in default_processors(settings.thumbnail_size, settings.preview_size)
    )


def missing_posters(items: list[MediaItem]) -> list[uuid.UUID]:
    """Videos uploaded while ffmpeg was unavailable, if it's available now."""
    ids = [
        i.id
        for i in items
        if i.kind == MediaKind.VIDEO
        and i.derivative_status == DerivativeStatus.UNSUPPORTED
        and i.id not in _in_flight
    ]
    return ids if ids and can_make_video_posters() else []


async def generate_derivatives(user_id: uuid.UUID, media_ids: list[uuid.UUID]) -> None:
    media_ids = [m for m in media_ids if m not in _in_flight]
    _in_flight.update(media_ids)
    try:
        await _generate(user_id, media_ids)
    finally:
        _in_flight.difference_update(media_ids)


async def _generate(user_id: uuid.UUID, media_ids: list[uuid.UUID]) -> None:
    settings = get_settings()
    processors = default_processors(settings.thumbnail_size, settings.preview_size)
    async with get_sessionmaker()() as session:
        user = await session.get(User, user_id)
        if user is None:
            return
        try:
            storage = await StorageService(session, get_storage_registry(), settings).provider_for(
                user
            )
        except StorageNotConnected:
            return
        service = DerivativeService(session, storage, processors)
        for media_id in media_ids:
            async with _limit():
                try:
                    await service.run(user_id, media_id)
                except Exception:
                    log.exception("Derivative job crashed for %s", media_id)
                    await session.rollback()
