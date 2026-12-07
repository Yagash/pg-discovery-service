"""Data access for users."""

from uuid import UUID

from python_backend_server.database import Repository

from models import User


class UserRepository(Repository[User]):
    model = User
    immutable_columns = frozenset({"created_at"})

    async def by_email(self, email: str) -> User | None:
        return await self.find_one(User.email == email)

    async def email_taken(self, email: str, *, exclude_id: UUID | None = None) -> bool:
        where = [User.email == email]
        if exclude_id is not None:
            where.append(User.id != exclude_id)
        return await self.exists(*where)
