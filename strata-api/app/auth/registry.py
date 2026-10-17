from functools import lru_cache

from app.auth.base import IdentityProvider
from app.auth.google import GoogleIdentityProvider
from app.core.config import get_settings
from app.db.models import AuthProvider


@lru_cache
def get_identity_providers() -> dict[AuthProvider, IdentityProvider]:
    s = get_settings()
    providers: list[IdentityProvider] = [
        GoogleIdentityProvider(s.google_client_id, s.google_client_secret, s.google_redirect_uri),
    ]
    return {p.provider: p for p in providers}
