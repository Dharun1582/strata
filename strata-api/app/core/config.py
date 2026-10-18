from functools import lru_cache

from pydantic import Field, model_validator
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
    # On Render it defaults to the service's own https://….onrender.com address.
    frontend_url: str = "http://localhost:5173"
    # Set by Render. Used as the default frontend_url there.
    render_external_url: str | None = None

    # Folder with the built frontend (strata/dist). When set, the API serves it too,
    # so the whole app runs on one origin. The Docker image sets this.
    static_dir: str | None = None

    # --- Google OAuth ------------------------------------------------------------
    google_client_id: str
    google_client_secret: str
    # Must exactly match an "Authorized redirect URI" in Google Cloud Console.
    # Defaults to <frontend_url>/api/auth/google/callback.
    google_redirect_uri: str = ""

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

    # How many photos get thumbnails at once. Each large or HEIC photo needs a few
    # hundred MB while it's processed, so use 1 on 512 MB machines.
    derivative_concurrency: int = Field(default=2, ge=1, le=8)

    @model_validator(mode="after")
    def _derive_urls(self) -> "Settings":
        if "frontend_url" not in self.model_fields_set and self.render_external_url:
            self.frontend_url = self.render_external_url
        self.frontend_url = self.frontend_url.rstrip("/")
        if not self.google_redirect_uri:
            self.google_redirect_uri = f"{self.frontend_url}/api/auth/google/callback"
        return self

    @property
    def cookie_secure(self) -> bool:
        return self.frontend_url.startswith("https://")


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
