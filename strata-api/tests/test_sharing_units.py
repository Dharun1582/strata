import os
import uuid

import pytest

os.environ.setdefault(
    "DATABASE_URL", "postgresql+asyncpg://postgres:postgres@localhost:5432/strata"
)
os.environ.setdefault("GOOGLE_CLIENT_ID", "test")
os.environ.setdefault("GOOGLE_CLIENT_SECRET", "test")
os.environ.setdefault("SESSION_SECRET", "x" * 40)
os.environ.setdefault("CREDENTIALS_ENCRYPTION_KEYS", "1:" + "A" * 43 + "=")

from app.core.passwords import hash_password, verify_password  # noqa: E402
from app.core.ratelimit import RateLimiter  # noqa: E402
from app.core.security import (  # noqa: E402
    create_session_token,
    create_share_token,
    decode_session_token,
    share_token_valid,
)
from app.core.slugs import SlugError, normalise_slug, slugify  # noqa: E402


def test_password_hash_roundtrip():
    stored = hash_password("goa-2026")
    assert stored.startswith("scrypt$") and "goa-2026" not in stored
    assert verify_password("goa-2026", stored)
    assert not verify_password("goa-2025", stored)
    assert not verify_password("x", "garbage")


def test_share_token_is_bound_to_album_and_password_version():
    aid = uuid.uuid4()
    tok = create_share_token(aid, 3, secret="s" * 32)
    assert share_token_valid(tok, aid, 3, secret="s" * 32)
    assert not share_token_valid(tok, aid, 4, secret="s" * 32)  # password changed
    assert not share_token_valid(tok, uuid.uuid4(), 3, secret="s" * 32)  # other album
    assert not share_token_valid(tok, aid, 3, secret="t" * 32)
    assert not share_token_valid(None, aid, 3, secret="s" * 32)
    # a share token is never accepted as a login session, and vice versa
    assert decode_session_token(tok, secret="s" * 32) is None
    session = create_session_token(aid, secret="s" * 32, ttl_days=1)
    assert not share_token_valid(session, aid, 3, secret="s" * 32)


def test_rate_limiter():
    rl = RateLimiter(limit=3, window_seconds=60)
    assert [rl.allow("k") for _ in range(4)] == [True, True, True, False]
    assert rl.allow("other")


def test_slugs():
    assert slugify("Riya & Arjun — Wedding 2026!") == "riya-arjun-wedding-2026"
    assert slugify("!!!") == "album"
    assert normalise_slug(" Goa-Trip ") == "goa-trip"
    for bad in ["goa trip", "goa--trip", "-goa", "goa_trip", "x" * 61]:
        with pytest.raises(SlugError):
            normalise_slug(bad)
