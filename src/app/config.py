"""Settings this service adds to the framework's, read from the environment and .env."""

import re
from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_SCHEMA_NAME = re.compile(r"^[a-z_][a-z0-9_]{0,62}$")


class ServiceSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # PostgreSQL schema that holds this service's tables, kept apart from other
    # apps sharing the database. Empty means the default schema (SQLite in tests).
    db_schema: str | None = "py_auth"

    # RSA private key (PEM) that signs access tokens. Production: inject
    # AUTH_SIGNING_KEY from a secret manager. Local development: point
    # AUTH_SIGNING_KEY_FILE at a PEM file (see scripts/generate_signing_key.py).
    auth_signing_key: SecretStr | None = None
    auth_signing_key_file: Path | None = None
    auth_access_token_ttl_seconds: int = Field(default=900, ge=60, le=86_400)

    @field_validator("db_schema")
    @classmethod
    def _valid_schema(cls, value: str | None) -> str | None:
        if not value:
            return None
        if not _SCHEMA_NAME.fullmatch(value):
            raise ValueError("DB_SCHEMA must be a lowercase SQL identifier, e.g. py_auth")
        return value

    def signing_key_pem(self) -> bytes:
        if self.auth_signing_key is not None:
            return self.auth_signing_key.get_secret_value().encode()
        if self.auth_signing_key_file is not None:
            return self.auth_signing_key_file.read_bytes()
        raise RuntimeError("Set AUTH_SIGNING_KEY or AUTH_SIGNING_KEY_FILE to sign access tokens")


@lru_cache
def get_service_settings() -> ServiceSettings:
    return ServiceSettings()
