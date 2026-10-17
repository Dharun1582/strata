from fastapi import APIRouter, HTTPException, status

from app.api.deps import CurrentUser, DbSession
from app.api.schemas import MeOut, UsernameAvailability, UsernameIn
from app.db.models import User
from app.services.users import UsernameError, UserService

router = APIRouter(prefix="/me", tags=["me"])


async def _me(user: User, service: UserService) -> MeOut:
    return MeOut(
        id=user.id,
        email=user.email,
        username=user.username,
        display_name=user.display_name,
        avatar_url=user.avatar_url,
        storage_backend=user.storage_backend,
        needs_onboarding=user.username is None,
        suggested_username=await service.suggest_username(user) if not user.username else None,
    )


@router.get("", response_model=MeOut)
async def get_me(user: CurrentUser, db: DbSession):
    return await _me(user, UserService(db))


@router.get("/username-available", response_model=UsernameAvailability)
async def username_available(username: str, user: CurrentUser, db: DbSession):
    try:
        ok = await UserService(db).is_available(username, user)
        return UsernameAvailability(username=username, available=ok, reason=None if ok else "Taken")
    except UsernameError as exc:
        return UsernameAvailability(username=username, available=False, reason=str(exc))


@router.put("/username", response_model=MeOut)
async def set_username(body: UsernameIn, user: CurrentUser, db: DbSession):
    service = UserService(db)
    try:
        user = await service.set_username(user, body.username)
    except UsernameError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from None
    return await _me(user, service)
