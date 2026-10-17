import httpx
from authlib.integrations.base_client import OAuthError
from authlib.integrations.starlette_client import OAuth
from starlette.requests import Request
from starlette.responses import Response

from app.auth.base import AuthError, ExternalIdentity, IdentityProvider
from app.db.models import AuthProvider

_GOOGLE_METADATA = "https://accounts.google.com/.well-known/openid-configuration"


class GoogleIdentityProvider(IdentityProvider):
    """OpenID Connect against Google, with PKCE. State lives in a signed session cookie."""

    provider = AuthProvider.GOOGLE

    def __init__(self, client_id: str, client_secret: str, redirect_uri: str):
        self._redirect_uri = redirect_uri
        oauth = OAuth()
        oauth.register(
            name="google",
            client_id=client_id,
            client_secret=client_secret,
            server_metadata_url=_GOOGLE_METADATA,
            client_kwargs={"scope": "openid email profile", "code_challenge_method": "S256"},
        )
        self._client = oauth.create_client("google")

    async def start_login(self, request: Request) -> Response:
        try:
            return await self._client.authorize_redirect(
                request, self._redirect_uri, prompt="select_account"
            )
        except httpx.HTTPError as exc:
            raise AuthError("Couldn't reach Google. Try again in a moment.") from exc

    async def finish_login(self, request: Request) -> ExternalIdentity:
        try:
            token = await self._client.authorize_access_token(request)
        except OAuthError as exc:
            raise AuthError(exc.description or exc.error or "Google sign-in failed") from exc
        except httpx.HTTPError as exc:
            raise AuthError("Couldn't reach Google. Try again in a moment.") from exc

        info = token.get("userinfo") or {}
        if not info.get("sub") or not info.get("email"):
            raise AuthError("Google did not return an account id and email")
        if not info.get("email_verified", False):
            raise AuthError("Your Google email address isn't verified")

        return ExternalIdentity(
            provider=self.provider,
            subject=str(info["sub"]),
            email=str(info["email"]).lower(),
            email_verified=True,
            name=info.get("name"),
            avatar_url=info.get("picture"),
        )
