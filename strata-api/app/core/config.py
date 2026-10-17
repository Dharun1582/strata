from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """All configuration comes from environment variables (or a local .env file)."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    environment: str = "development"

    # --- Database (Supabase Postgres) ------------------------------------------
    # e.g. postgresql+asyncpg://postgres.<ref>:<password>@aws-0-<region>.pooler.supabase.com:5432/postgres
    database_url: str

    # --- URLs --------------------------------------------------------------------
    # Where the browser reaches the frontend. Used for post-login redirects and CORS.
    frontend_url: str = "http://localhost:5173"

    # --- Google OAuth ------------------------------------------------------------
    google_client_id: str
    google_client_secret: str
    # Must exactly match an "Authorized redirect URI" in Google Cloud Console.
    google_redirect_uri: str = "http://localhost:5173/api/auth/google/callback"

    # --- Secrets -----------------------------------------------------------------
    # Signs the session cookie (JWT). Any long random string.
    session_secret: str = Field(min_length=32)
    session_ttl_days: int = 7
    # Base64-encoded 32-byte keys for AES-256-GCM, keyed by version.
    # Format: "1:<base64key>" or "1:<key1>,2:<key2>" while rotating.
    # The highest version encrypts new data; all listed versions can decrypt.
    credentials_encryption_keys: str

    # --- Storage -----------------------------------------------------------------
    # Allow custom S3 endpoints on localhost/private networks (only for testing
    # against a local S3 emulator). Keep false so users can't point the server at
    # internal hosts.
    allow_private_storage_endpoints: bool = False

    # --- Media -------------------------------------------------------------------
    presigned_url_ttl_seconds: int = 3600
    max_upload_bytes: int = 5 * 1024**3  # single-PUT S3 limit
    thumbnail_size: int = 400
    preview_size: int = 1600

    @property
    def cookie_secure(self) -> bool:
        return self.frontend_url.startswith("https://")


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
