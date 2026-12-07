"""Service-owned models. Import every model here so Alembic sees it."""

from .base import SCHEMA, Base
from .user import User

__all__ = ["SCHEMA", "Base", "User"]
