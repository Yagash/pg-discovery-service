"""Business logic for users: sign-up, sign-in and account management.

Each write runs in one transaction. Passwords are hashed before the
transaction starts, so slow hashing never holds a database connection open
longer than needed.
"""

from collections.abc import Iterable, Mapping
from typing import Any
from uuid import UUID

from python_backend_server.database import SessionDep, atomic, utcnow
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.passwords import hash_password, needs_rehash, verify_password
from app.security import DEFAULT_ROLES
from models import User as UserModel
from repositories.user_repository import UserRepository
from schemas.user import User


class UserNotFoundError(Exception):
    pass


class EmailTakenError(Exception):
    pass


class InvalidCredentialsError(Exception):
    """Unknown email, wrong password or disabled account: deliberately indistinguishable."""


class WrongPasswordError(Exception):
    """The current password given to change a password does not match."""


class UserService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._users = UserRepository(session)

    async def _require(self, user_id: UUID) -> UserModel:
        user = await self._users.get(user_id)
        if user is None:
            raise UserNotFoundError(user_id)
        return user

    # Sign-up and sign-in ---------------------------------------------------

    async def register(self, email: str, password: str, full_name: str | None) -> User:
        return await self.create(email, password, full_name, roles=DEFAULT_ROLES)

    async def authenticate(self, email: str, password: str) -> User:
        user = await self._users.by_email(email)
        valid = await verify_password(user.password_hash if user else None, password)
        if user is None or not valid or not user.is_active:
            raise InvalidCredentialsError
        changes: dict[str, Any] = {"last_login_at": utcnow()}
        if needs_rehash(user.password_hash):
            changes["password_hash"] = await hash_password(password)
        async with atomic(self._session):
            await self._users.update(user, changes)
        return User.model_validate(user)

    # Reads -----------------------------------------------------------------

    async def get(self, user_id: UUID) -> User:
        return User.model_validate(await self._require(user_id))

    async def get_active(self, user_id: UUID) -> User | None:
        """The user if they still exist and are active, else None."""
        user = await self._users.get(user_id)
        return User.model_validate(user) if user and user.is_active else None

    async def page(self, limit: int, offset: int) -> tuple[list[User], int]:
        items, total = await self._users.page(
            limit=limit, offset=offset, order_by=[UserModel.created_at, UserModel.id]
        )
        return [User.model_validate(item) for item in items], total

    # Writes ----------------------------------------------------------------

    async def create(
        self,
        email: str,
        password: str,
        full_name: str | None,
        *,
        roles: Iterable[str],
        is_active: bool = True,
    ) -> User:
        password_hash = await hash_password(password)
        try:
            async with atomic(self._session):
                if await self._users.email_taken(email):
                    raise EmailTakenError(email)
                user = await self._users.add(
                    UserModel(
                        email=email,
                        full_name=full_name,
                        password_hash=password_hash,
                        roles=sorted(set(roles)),
                        is_active=is_active,
                    )
                )
        except IntegrityError as error:  # a concurrent sign-up with the same email
            raise EmailTakenError(email) from error
        return User.model_validate(user)

    async def update(self, user_id: UUID, changes: Mapping[str, Any]) -> User:
        """Apply ``changes`` (email, full_name, roles, is_active, password)."""
        values = dict(changes)
        if "password" in values:
            values["password_hash"] = await hash_password(values.pop("password"))
        if "roles" in values:
            values["roles"] = sorted(set(values["roles"]))
        try:
            async with atomic(self._session):
                user = await self._require(user_id)
                email = values.get("email")
                if email is not None and await self._users.email_taken(email, exclude_id=user_id):
                    raise EmailTakenError(email)
                await self._users.update(user, values)
        except IntegrityError as error:
            raise EmailTakenError(values.get("email")) from error
        return User.model_validate(user)

    async def change_password(self, user_id: UUID, current: str, new: str) -> None:
        user = await self._require(user_id)
        if not await verify_password(user.password_hash, current):
            raise WrongPasswordError
        await self.update(user_id, {"password": new})

    async def delete(self, user_id: UUID) -> None:
        async with atomic(self._session):
            await self._users.delete(await self._require(user_id))


def get_user_service(session: SessionDep) -> UserService:
    """FastAPI dependency: a service bound to this request's database session."""
    return UserService(session)
