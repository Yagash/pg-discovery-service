from datetime import datetime

from python_backend_server.database import TimestampMixin, UUIDPrimaryKeyMixin
from sqlalchemy import JSON, String, true
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


class User(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "users"

    # Stored lowercase, so uniqueness is case-insensitive.
    email: Mapped[str] = mapped_column(String(320), unique=True)
    full_name: Mapped[str | None] = mapped_column(String(200), default=None)
    # Argon2id hash; the password itself is never stored.
    password_hash: Mapped[str] = mapped_column(String(255))
    roles: Mapped[list[str]] = mapped_column(JSON, default=list)
    is_active: Mapped[bool] = mapped_column(default=True, server_default=true())
    last_login_at: Mapped[datetime | None] = mapped_column(default=None)
