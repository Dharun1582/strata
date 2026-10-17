"""Derivative generation (thumbnails, previews, metadata).

Each processor handles one family of media. Add a new one (e.g. PDFs) by
implementing `MediaProcessor` and adding it to `default_processors()`.
"""

from __future__ import annotations

import asyncio
import io
import logging
import shutil
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import UTC, datetime
from functools import lru_cache

from PIL import Image, ImageOps

from app.db.models import MediaItem, MediaKind
from app.storage.base import StorageProvider

log = logging.getLogger(__name__)

try:  # HEIC/HEIF support (iPhone photos)
    from pillow_heif import register_heif_opener

    register_heif_opener()
except Exception:  # pragma: no cover
    log.warning("pillow-heif unavailable; HEIC files won't get thumbnails")

MAX_IMAGE_BYTES = 200 * 1024 * 1024
_EXIF_IFD = 0x8769
_DATETIME_ORIGINAL = 36867
_DATETIME = 306


@dataclass
class ProcessResult:
    width: int | None = None
    height: int | None = None
    taken_at: datetime | None = None
    thumbnail: bytes | None = None
    preview: bytes | None = None


class MediaProcessor(ABC):
    @abstractmethod
    def supports(self, item: MediaItem) -> bool: ...

    @abstractmethod
    async def process(self, item: MediaItem, storage: StorageProvider) -> ProcessResult: ...


def _webp(img: Image.Image, size: int, quality: int) -> bytes:
    copy = img.copy()
    copy.thumbnail((size, size), Image.Resampling.LANCZOS)
    if copy.mode not in ("RGB", "RGBA"):
        copy = copy.convert("RGBA" if "A" in copy.getbands() else "RGB")
    buf = io.BytesIO()
    copy.save(buf, format="WEBP", quality=quality, method=4)
    return buf.getvalue()


def _taken_at(img: Image.Image) -> datetime | None:
    try:
        exif = img.getexif()
        raw = exif.get_ifd(_EXIF_IFD).get(_DATETIME_ORIGINAL) or exif.get(_DATETIME)
        if raw:
            # EXIF has no timezone; treat as UTC so sorting is stable.
            return datetime.strptime(str(raw).strip(), "%Y:%m:%d %H:%M:%S").replace(tzinfo=UTC)
    except Exception:
        pass
    return None


def _derive_from_image(data: bytes, thumb_size: int, preview_size: int) -> ProcessResult:
    with Image.open(io.BytesIO(data)) as img:
        taken = _taken_at(img)
        img = ImageOps.exif_transpose(img)
        return ProcessResult(
            width=img.width,
            height=img.height,
            taken_at=taken,
            thumbnail=_webp(img, thumb_size, 78),
            preview=_webp(img, preview_size, 85) if preview_size else None,
        )


class ImageProcessor(MediaProcessor):
    def __init__(self, thumb_size: int, preview_size: int):
        self.thumb_size = thumb_size
        self.preview_size = preview_size

    def supports(self, item: MediaItem) -> bool:
        return item.kind == MediaKind.IMAGE and item.content_type != "image/svg+xml"

    async def process(self, item: MediaItem, storage: StorageProvider) -> ProcessResult:
        data = await storage.get_bytes(item.object_key, max_bytes=MAX_IMAGE_BYTES)
        return await asyncio.to_thread(_derive_from_image, data, self.thumb_size, self.preview_size)


def find_ffmpeg() -> str | None:
    """ffmpeg on PATH, else the copy bundled with the imageio-ffmpeg package."""
    found = shutil.which("ffmpeg")
    if found:
        return found
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:  # package missing or no binary for this platform
        return None


class VideoProcessor(MediaProcessor):
    """Grabs a poster frame with ffmpeg, streaming from a presigned URL."""

    def __init__(self, thumb_size: int, ffmpeg_path: str | None = None):
        self.thumb_size = thumb_size
        self.ffmpeg = ffmpeg_path or find_ffmpeg()
        if self.ffmpeg is None:
            log.warning("ffmpeg not found; videos won't get thumbnails")

    def supports(self, item: MediaItem) -> bool:
        return item.kind == MediaKind.VIDEO and self.ffmpeg is not None

    async def _frame(self, url: str, seek: str) -> bytes:
        proc = await asyncio.create_subprocess_exec(
            self.ffmpeg, "-v", "error", "-ss", seek, "-i", url,
            "-frames:v", "1", "-f", "image2", "-c:v", "png", "pipe:1",
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
        )  # fmt: skip
        try:
            out, _ = await asyncio.wait_for(proc.communicate(), timeout=60)
        except TimeoutError:
            proc.kill()
            return b""
        return out if proc.returncode == 0 else b""

    async def process(self, item: MediaItem, storage: StorageProvider) -> ProcessResult:
        url = storage.presign_download(item.object_key, expires_in=600)
        frame = await self._frame(url, "1") or await self._frame(url, "0")
        if not frame:
            raise RuntimeError("ffmpeg could not extract a frame")
        result = await asyncio.to_thread(_derive_from_image, frame, self.thumb_size, 0)
        result.taken_at = None
        return result


@lru_cache(maxsize=4)
def default_processors(thumb_size: int, preview_size: int) -> tuple[MediaProcessor, ...]:
    return (ImageProcessor(thumb_size, preview_size), VideoProcessor(thumb_size))
