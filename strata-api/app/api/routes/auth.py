import logging
from urllib.parse import urlencode

from fastapi import APIRouter, HTTPException, Request, Response, status
from fastapi.responses import RedirectResponse

from app.api.deps import DbSession, SettingsDep
from app.auth.base import AuthError
from app.auth.registry import get_identity_providers
from app.core.security import SESSION_COOKIE, create_session_token
from app.db.models import AuthProvider
from app.services.users import UserService

log = logging.getLogger(__name__)
router = APIRouter(prefix="/auth", tags=["auth"])


def _provider(name: str):
    try:
        return get_identity_providers()[AuthProvider(name)]
    except (ValueError, KeyError):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown sign-in provider") from None


def _login_error(settings, message: str) -> RedirectResponse:
    query = urlencode({"error": message})
    return RedirectResponse(f"{settings.frontend_url}/login?{query}", status_code=302)


@router.get("/{provider}/login")
async def login(provider: str, request: Request, settings: SettingsDep):
    try:
        return await _provider(provider).start_login(request)
    except AuthError as exc:
        log.warning("Could not start sign-in: %s", exc)
        return _login_error(settings, str(exc))


@router.get("/{provider}/callback")
async def callback(provider: str, request: Request, db: DbSession, settings: SettingsDep):
    try:
        identity = await _provider(provider).finish_login(request)
    except AuthError as exc:
        log.info("Sign-in failed: %s", exc)
        return _login_error(settings, str(exc))

    user = await UserService(db).sign_in(identity)
    next_path = "/" if user.username else "/onboarding"
    response = RedirectResponse(f"{settings.frontend_url}{next_path}", status_code=302)
    response.set_cookie(
        SESSION_COOKIE,
        create_session_token(
            user.id, secret=settings.session_secret, ttl_days=settings.session_ttl_days
        ),
        max_age=settings.session_ttl_days * 86400,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path="/",
    )
    return response


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(settings: SettingsDep):
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    response.delete_cookie(SESSION_COOKIE, path="/", secure=settings.cookie_secure, samesite="lax")
    return response
