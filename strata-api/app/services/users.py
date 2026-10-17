import re
import secrets

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.base import ExternalIdentity
from app.db.models import User
from app.repositories.users import UserRepository

USERNAME_RE = re.compile(r"^[a-z0-9_]{3,30}$")
RESERVED_USERNAMES = {
    "admin", "api", "app", "auth", "help", "login", "logout", "me", "root", "settings",
    "strata", "support", "system", "www",
    # Published albums live at /@username/…; these would clash with the dev server's
    # own /@vite, /@fs and /@id URLs or with static files.
    "vite", "fs", "id", "assets", "src", "node_modules", "public", "static", "view",
}  # fmt: skip


class UsernameError(Exception):
    pass


def normalise_username(raw: str) -> str:
    username = raw.strip().lower()
    if not USERNAME_RE.fullmatch(username):
        raise UsernameError("3–30 characters: lowercase letters, numbers and underscores")
    if username in RESERVED_USERNAMES:
        raise UsernameError("That username is reserved")
    return username


class UserService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.users = UserRepository(session)

    async def sign_in(self, identity: ExternalIdentity) -> User:
        """Find or create the user for an external identity, then commit."""
        user = await self.users.get_by_identity(identity.provider, identity.subject)
        if user is not None:
            await self.users.touch_identity(identity.provider, identity.subject)
            if identity.avatar_url and user.avatar_url != identity.avatar_url:
                user.avatar_url = identity.avatar_url
        else:
            # Same verified email from another provider → link to the existing account.
            user = await self.users.get_by_email(identity.email)
            if user is None:
                user = await self.users.create(
                    email=identity.email,
                    display_name=identity.name,
                    avatar_url=identity.avatar_url,
                )
            await self.users.add_identity(
                user.id, identity.provider, identity.subject, identity.email
            )
        await self.session.commit()
        return user

    async def suggest_username(self, user: User) -> str:
        base = re.sub(r"[^a-z0-9_]", "", user.email.split("@")[0].lower())[:24]
        if len(base) < 3:
            base = (base + "user")[:24]
        candidate = base
        for _ in range(10):
            if candidate not in RESERVED_USERNAMES and not await self.users.username_exists(
                candidate, exclude_user=user.id
            ):
                return candidate
            candidate = f"{base}_{secrets.randbelow(10_000)}"
        return f"{base}_{secrets.token_hex(3)}"

    async def is_available(self, raw: str, user: User) -> bool:
        username = normalise_username(raw)
        return not await self.users.username_exists(username, exclude_user=user.id)

    async def set_username(self, user: User, raw: str) -> User:
        username = normalise_username(raw)
        if await self.users.username_exists(username, exclude_user=user.id):
            raise UsernameError("That username is taken")
        user.username = username
        try:
            await self.session.commit()
        except IntegrityError as exc:  # lost a race for the same name
            await self.session.rollback()
            raise UsernameError("That username is taken") from exc
        return user
