import os
import uuid

import pytest

# Settings are read lazily; give tests harmless values.
os.environ.setdefault(
    "DATABASE_URL", "postgresql+asyncpg://postgres:postgres@localhost:5432/strata"
)
os.environ.setdefault("GOOGLE_CLIENT_ID", "test")
os.environ.setdefault("GOOGLE_CLIENT_SECRET", "test")
os.environ.setdefault("SESSION_SECRET", "x" * 40)
os.environ.setdefault("CREDENTIALS_ENCRYPTION_KEYS", "1:" + "A" * 43 + "=")

from app.core.crypto import AesGcmCipher, DecryptionError, generate_key  # noqa: E402
from app.core.security import create_session_token, decode_session_token  # noqa: E402
from app.db.models import MediaKind  # noqa: E402
from app.media import types as mt  # noqa: E402
from app.services.users import UsernameError, normalise_username  # noqa: E402


def test_cipher_roundtrip_and_context_binding():
    cipher = AesGcmCipher.from_config(f"1:{generate_key()}")
    value = cipher.encrypt("AKIAEXAMPLE", context="s3:user-a:key")
    assert cipher.decrypt(value, context="s3:user-a:key") == "AKIAEXAMPLE"
    with pytest.raises(DecryptionError):
        cipher.decrypt(value, context="s3:user-b:key")


def test_cipher_rotation_decrypts_old_versions():
    k1, k2 = generate_key(), generate_key()
    old = AesGcmCipher.from_config(f"1:{k1}").encrypt("s", context="c")
    rotated = AesGcmCipher.from_config(f"1:{k1},2:{k2}")
    assert rotated.decrypt(old, context="c") == "s"
    assert rotated.encrypt("s", context="c").key_version == 2


def test_session_token():
    uid = uuid.uuid4()
    token = create_session_token(uid, secret="s" * 32, ttl_days=1)
    assert decode_session_token(token, secret="s" * 32) == uid
    assert decode_session_token(token, secret="t" * 32) is None
    assert decode_session_token("garbage", secret="s" * 32) is None


@pytest.mark.parametrize("raw,expected", [("Alice_1", "alice_1"), ("  bob  ", "bob")])
def test_username_ok(raw, expected):
    assert normalise_username(raw) == expected


@pytest.mark.parametrize("raw", ["ab", "has space", "émoji", "admin", "vite", "assets", "x" * 31])
def test_username_rejected(raw):
    with pytest.raises(UsernameError):
        normalise_username(raw)


def test_media_types():
    assert mt.guess_content_type("IMG_0001.HEIC") == "image/heic"
    assert mt.kind_for(mt.guess_content_type("clip.mov")) == MediaKind.VIDEO
    assert mt.kind_for("application/pdf") == MediaKind.OTHER
    assert mt.safe_filename("../../etc/passwd") == "passwd"
    assert mt.safe_filename("C:\\photos\\a b.jpg") == "a b.jpg"
