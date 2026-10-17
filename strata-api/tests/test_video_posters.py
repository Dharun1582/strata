import uuid

from app.db.models import DerivativeStatus, MediaItem, MediaKind
from app.media import processors
from app.services import jobs


def _video(status: DerivativeStatus) -> MediaItem:
    return MediaItem(id=uuid.uuid4(), kind=MediaKind.VIDEO, derivative_status=status)


def test_find_ffmpeg_falls_back_to_bundled(monkeypatch):
    monkeypatch.setattr(processors.shutil, "which", lambda _: None)
    import sys
    import types

    fake = types.SimpleNamespace(get_ffmpeg_exe=lambda: "/bundled/ffmpeg")
    monkeypatch.setitem(sys.modules, "imageio_ffmpeg", fake)
    assert processors.find_ffmpeg() == "/bundled/ffmpeg"


def test_missing_posters_only_unsupported_videos(monkeypatch):
    monkeypatch.setattr(jobs, "can_make_video_posters", lambda: True)
    old = _video(DerivativeStatus.UNSUPPORTED)
    done = _video(DerivativeStatus.READY)
    photo = MediaItem(
        id=uuid.uuid4(), kind=MediaKind.IMAGE, derivative_status=DerivativeStatus.UNSUPPORTED
    )
    assert jobs.missing_posters([old, done, photo]) == [old.id]
    monkeypatch.setattr(jobs, "can_make_video_posters", lambda: False)
    assert jobs.missing_posters([old]) == []
