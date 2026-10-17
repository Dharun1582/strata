import uuid

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import AuthProvider, StorageBackend, User, UserIdentity


class UserRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get(self, user_id: uuid.UUID) -> User | None:
        return await self.session.get(User, user_id)

    async def get_by_email(self, email: str) -> User | None:
        return await self.session.scalar(select(User).where(User.email == email.lower()))

    async def get_by_identity(self, provider: AuthProvider, subject: str) -> User | None:
        stmt = (
            select(User)
            .join(UserIdentity, UserIdentity.user_id == User.id)
            .where(UserIdentity.provider == provider, UserIdentity.provider_subject == subject)
        )
        return await self.session.scalar(stmt)

    async def username_exists(
        self, username: str, *, exclude_user: uuid.UUID | None = None
    ) -> bool:
        stmt = select(User.id).where(User.username == username)
        if exclude_user:
            stmt = stmt.where(User.id != exclude_user)
        return (await self.session.scalar(stmt)) is not None

    async def create(self, *, email: str, display_name: str | None, avatar_url: str | None) -> User:
        user = User(email=email.lower(), display_name=display_name, avatar_url=avatar_url)
        self.session.add(user)
        await self.session.flush()
        return user

    async def add_identity(
        self, user_id: uuid.UUID, provider: AuthProvider, subject: str, email: str | None
    ) -> None:
        self.session.add(
            UserIdentity(user_id=user_id, provider=provider, provider_subject=subject, email=email)
        )
        await self.session.flush()

    async def touch_identity(self, provider: AuthProvider, subject: str) -> None:
        await self.session.execute(
            update(UserIdentity)
            .where(UserIdentity.provider == provider, UserIdentity.provider_subject == subject)
            .values(last_login_at=func.now())
        )

    async def set_storage_backend(self, user_id: uuid.UUID, backend: StorageBackend | None) -> None:
        await self.session.execute(
            update(User).where(User.id == user_id).values(storage_backend=backend)
        )
