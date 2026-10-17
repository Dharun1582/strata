from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.security import SESSION_COOKIE, decode_session_token
from app.db.models import User
from app.db.session import get_db
from app.services.media import MediaService
from app.services.storage import StorageNotConnected, StorageService
from app.storage.base import StorageProvider
from app.storage.registry import StorageRegistry, get_storage_registry

DbSession = Annotated[AsyncSession, Depends(get_db)]
SettingsDep = Annotated[Settings, Depends(get_settings)]
RegistryDep = Annotated[StorageRegistry, Depends(get_storage_registry)]


async def current_user(request: Request, db: DbSession, settings: SettingsDep) -> User:
    token = request.cookies.get(SESSION_COOKIE)
    user_id = decode_session_token(token, secret=settings.session_secret) if token else None
    user = await db.get(User, user_id) if user_id else None
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not signed in")
    return user


CurrentUser = Annotated[User, Depends(current_user)]


async def onboarded_user(user: CurrentUser) -> User:
    if not user.username:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Choose a username first")
    return user


OnboardedUser = Annotated[User, Depends(onboarded_user)]


def storage_service(db: DbSession, registry: RegistryDep, settings: SettingsDep) -> StorageService:
    return StorageService(db, registry, settings)


StorageServiceDep = Annotated[StorageService, Depends(storage_service)]


async def user_storage(user: OnboardedUser, service: StorageServiceDep) -> StorageProvider:
    try:
        return await service.provider_for(user)
    except StorageNotConnected:
        raise HTTPException(status.HTTP_409_CONFLICT, "Connect your storage first") from None


UserStorage = Annotated[StorageProvider, Depends(user_storage)]


def media_service(db: DbSession, storage: UserStorage, settings: SettingsDep) -> MediaService:
    return MediaService(db, storage, settings)


MediaServiceDep = Annotated[MediaService, Depends(media_service)]
