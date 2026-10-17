"""Sign-in provider abstraction. Google today; GitHub/Apple/email later."""

from abc import ABC, abstractmethod
from dataclasses import dataclass

from starlette.requests import Request
from starlette.responses import Response

from app.db.models import AuthProvider


class AuthError(Exception):
    pass


@dataclass(frozen=True)
class ExternalIdentity:
    provider: AuthProvider
    subject: str  # the provider's stable user id
    email: str
    email_verified: bool
    name: str | None = None
    avatar_url: str | None = None


class IdentityProvider(ABC):
    provider: AuthProvider

    @abstractmethod
    async def start_login(self, request: Request) -> Response:
        """Redirect the browser to the provider's consent screen."""

    @abstractmethod
    async def finish_login(self, request: Request) -> ExternalIdentity:
        """Handle the provider's callback and return who signed in. Raise AuthError on failure."""
