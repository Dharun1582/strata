"""Session tokens: a signed JWT in an httpOnly cookie."""

import uuid
from datetime import UTC, datetime, timedelta

import jwt

SESSION_COOKIE = "strata_session"
_ALGORITHM = "HS256"
_ISSUER = "strata-api"


def create_session_token(user_id: uuid.UUID, *, secret: str, ttl_days: int) -> str:
    now = datetime.now(UTC)
    payload = {
        "sub": str(user_id),
        "iat": now,
        "exp": now + timedelta(days=ttl_days),
        "iss": _ISSUER,
    }
    return jwt.encode(payload, secret, algorithm=_ALGORITHM)


def decode_session_token(token: str, *, secret: str) -> uuid.UUID | None:
    try:
        payload = jwt.decode(token, secret, algorithms=[_ALGORITHM], issuer=_ISSUER)
        return uuid.UUID(payload["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        return None


# --- access to password-protected published albums ---------------------------------

_SHARE_ACCESS = "share-access"


def share_access_cookie(album_id: uuid.UUID) -> str:
    return f"strata_share_{album_id.hex}"


def create_share_token(
    album_id: uuid.UUID, password_version: int, *, secret: str, ttl_days: int = 30
) -> str:
    now = datetime.now(UTC)
    payload = {
        "aid": str(album_id),
        "pv": password_version,
        "typ": _SHARE_ACCESS,
        "iat": now,
        "exp": now + timedelta(days=ttl_days),
        "iss": _ISSUER,
    }
    return jwt.encode(payload, secret, algorithm=_ALGORITHM)


def share_token_valid(
    token: str | None, album_id: uuid.UUID, password_version: int, *, secret: str
) -> bool:
    if not token:
        return False
    try:
        payload = jwt.decode(token, secret, algorithms=[_ALGORITHM], issuer=_ISSUER)
    except jwt.PyJWTError:
        return False
    return (
        payload.get("typ") == _SHARE_ACCESS
        and payload.get("aid") == str(album_id)
        and payload.get("pv") == password_version
    )
