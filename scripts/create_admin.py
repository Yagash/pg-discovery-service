"""Create the first admin account (or make an existing user an admin).

    python scripts/create_admin.py admin@example.com

Prompts for the password, so it never appears in shell history. Uses
DATABASE_URL from the environment or .env; run the migrations first
(python-backend-server db upgrade).
"""

import argparse
import asyncio
import getpass
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from pydantic import TypeAdapter, ValidationError
from python_backend_server import get_settings
from python_backend_server.database import Database

from app.fields import Email, NewPassword
from app.security import ROLE_ADMIN
from repositories.user_repository import UserRepository
from services.user_service import UserService


async def run(email: str, password: str | None, full_name: str | None) -> str:
    database = Database.from_settings(get_settings())
    try:
        async with database.session() as session:
            existing = await UserRepository(session).by_email(email)
            service = UserService(session)
            if existing is not None:
                roles = sorted({*existing.roles, ROLE_ADMIN})
                await service.update(existing.id, {"roles": roles, "is_active": True})
                return f"{email} already existed: now an active admin (password unchanged)."
            assert password is not None
            await service.create(email, password, full_name, roles=[ROLE_ADMIN])
            return f"Created admin {email}."
    finally:
        await database.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("email")
    parser.add_argument("--full-name", default=None)
    args = parser.parse_args()
    try:
        email = TypeAdapter(Email).validate_python(args.email)
    except ValidationError:
        sys.exit("Not a valid email address.")

    password = getpass.getpass("Password (ignored if the user exists): ")
    if password:
        if getpass.getpass("Repeat password: ") != password:
            sys.exit("Passwords do not match.")
        try:
            TypeAdapter(NewPassword).validate_python(password)
        except ValidationError:
            sys.exit("Password must be 8 to 128 characters.")
    print(asyncio.run(run(email, password or None, args.full_name)))


if __name__ == "__main__":
    main()
