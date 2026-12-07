"""Shared fixtures.

Each test gets a fresh SQLite database, migrated with the service's real
Alembic migrations, and a throwaway token-signing key. Tests run from a
temporary directory, so the developer's .env (with the real DATABASE_URL) is
never read.

TEST_DATABASE_URL=postgresql+psycopg_async://... runs them against
PostgreSQL instead. Use a throwaway database: every test drops the tables.
"""

import os

# SQLite has no schemas: keep the tables in the default schema. This must be
# set before the models are imported (they read it at import time).
os.environ["DB_SCHEMA"] = ""

from collections.abc import Callable, Iterator
from pathlib import Path
from uuid import uuid4

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from python_backend_server import get_settings
from python_backend_server.database import migrations

from app.config import get_service_settings
from app.tokens import TokenSigner

MIGRATIONS = Path(__file__).parent / "src" / "migrations"
ISSUER = "https://auth.test"
AUDIENCE = "python-stater-template"
SIGNING_KEY_PEM = (
    rsa.generate_private_key(public_exponent=65537, key_size=2048)
    .private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    )
    .decode()
)
SIGNER = TokenSigner.from_pem(
    SIGNING_KEY_PEM.encode(), issuer=ISSUER, audience=AUDIENCE, ttl_seconds=900
)


@pytest.fixture(autouse=True)
def environment(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    monkeypatch.chdir(tmp_path)  # no .env here
    url = os.environ.get("TEST_DATABASE_URL") or f"sqlite+aiosqlite:///{tmp_path / 'test.db'}"
    for name in ("JWT_JWKS_URL", "JWT_JWKS_JSON", "AUTH_SIGNING_KEY_FILE"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("JWT_ISSUER", ISSUER)
    monkeypatch.setenv("JWT_AUDIENCE", AUDIENCE)
    monkeypatch.setenv("AUTH_SIGNING_KEY", SIGNING_KEY_PEM)
    get_settings.cache_clear()
    get_service_settings.cache_clear()
    config = migrations.alembic_config(MIGRATIONS, url)
    migrations.upgrade(config)
    yield url
    migrations.downgrade(config, "base")
    get_settings.cache_clear()
    get_service_settings.cache_clear()


@pytest.fixture
def signer() -> TokenSigner:
    return SIGNER


@pytest.fixture
def token_headers() -> Callable[..., dict[str, str]]:
    """Headers with a valid token for ``roles``, without a user in the database."""

    def make(*roles: str, subject: str | None = None) -> dict[str, str]:
        token = SIGNER.issue(subject or str(uuid4()), roles)
        return {"Authorization": f"Bearer {token}"}

    return make


@pytest.fixture
def editor_headers(token_headers: Callable[..., dict[str, str]]) -> dict[str, str]:
    """May read and manage notes."""
    return token_headers("editor")


@pytest.fixture
def viewer_headers(token_headers: Callable[..., dict[str, str]]) -> dict[str, str]:
    """May only read notes."""
    return token_headers("viewer")


@pytest.fixture
def admin_headers(token_headers: Callable[..., dict[str, str]]) -> dict[str, str]:
    """May read and manage users."""
    return token_headers("admin")
