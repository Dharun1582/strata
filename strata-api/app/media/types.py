import mimetypes
import posixpath
import re
import uuid
from datetime import datetime

from app.db.models import MediaKind

_EXTRA_TYPES = {
    ".heic": "image/heic",
    ".heif": "image/heif",
    ".webp": "image/webp",
    ".avif": "image/avif",
    ".mkv": "video/x-matroska",
    ".mov": "video/quicktime",
    ".m4v": "video/x-m4v",
    ".3gp": "video/3gpp",
}

# Prefix for files Strata itself creates (thumbnails, previews, probes).
INTERNAL_PREFIX = ".strata/"


def guess_content_type(filename: str, declared: str | None = None) -> str:
    if declared and declared != "application/octet-stream":
        return declared
    ext = posixpath.splitext(filename.lower())[1]
    return _EXTRA_TYPES.get(ext) or mimetypes.guess_type(filename)[0] or "application/octet-stream"


def kind_for(content_type: str) -> MediaKind:
    if content_type.startswith("image/"):
        return MediaKind.IMAGE
    if content_type.startswith("video/"):
        return MediaKind.VIDEO
    return MediaKind.OTHER


def safe_filename(name: str) -> str:
    name = posixpath.basename(name.replace("\\", "/")).strip() or "file"
    name = re.sub(r"[^\w.\- ]+", "_", name)
    return name[:150]


def new_object_key(filename: str, now: datetime) -> str:
    return f"media/{now:%Y/%m}/{uuid.uuid4().hex}/{safe_filename(filename)}"


def thumb_key(media_id: uuid.UUID) -> str:
    return f"{INTERNAL_PREFIX}thumbs/{media_id}.webp"


def preview_key(media_id: uuid.UUID) -> str:
    return f"{INTERNAL_PREFIX}previews/{media_id}.webp"
