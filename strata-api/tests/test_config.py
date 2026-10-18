from app.core.config import Settings

BASE = dict(
    database_url="postgresql://u:p@h/db",
    google_client_id="id",
    google_client_secret="secret",
    session_secret="x" * 40,
    credentials_encryption_keys="1:abc",
)


def _settings(**kw) -> Settings:
    return Settings(_env_file=None, **{**BASE, **kw})


def test_local_defaults():
    s = _settings()
    assert s.frontend_url == "http://localhost:5173"
    assert s.google_redirect_uri == "http://localhost:5173/api/auth/google/callback"
    assert not s.cookie_secure


def test_render_address_is_used_when_frontend_url_is_not_set():
    s = _settings(render_external_url="https://strata-abc.onrender.com")
    assert s.frontend_url == "https://strata-abc.onrender.com"
    assert s.google_redirect_uri == "https://strata-abc.onrender.com/api/auth/google/callback"
    assert s.cookie_secure


def test_explicit_frontend_url_wins_for_a_custom_domain():
    s = _settings(
        frontend_url="https://photos.example.com/",
        render_external_url="https://strata-abc.onrender.com",
    )
    assert s.frontend_url == "https://photos.example.com"
    assert s.google_redirect_uri == "https://photos.example.com/api/auth/google/callback"
