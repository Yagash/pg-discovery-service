"""Alembic environment.

The database URL comes from DATABASE_URL (environment or .env), never from a
file in the repository. Migrations only ever look at this service's schema
(DB_SCHEMA, default py_auth): tables of other apps sharing the database are
neither changed nor proposed for removal by autogenerate.
"""

from typing import Any

from alembic import context
from python_backend_server.database.migrations import (
    resolve_database_url,
    run_migrations,
    with_connection,
)
from sqlalchemy import Connection, text

from models import SCHEMA, Base


def _create_schema(connection: Connection) -> None:
    if connection.dialect.name == "postgresql":
        # SCHEMA is validated as a plain identifier in app.config.
        connection.execute(text(f'CREATE SCHEMA IF NOT EXISTS "{SCHEMA}"'))
        connection.commit()


def _only_this_schema(name: str | None, type_: str, parent_names: Any) -> bool:
    if type_ == "schema":
        return name == SCHEMA
    return True


if SCHEMA and not context.is_offline_mode() and "connection" not in context.config.attributes:
    # alembic_version lives in SCHEMA too, so it must exist before Alembic starts.
    with_connection(resolve_database_url(context.config), _create_schema)

run_migrations(
    Base.metadata,
    version_table_schema=SCHEMA,
    include_schemas=bool(SCHEMA),
    include_name=_only_this_schema,
)
