"""Declarative base whose tables all live in this service's own schema."""

from datetime import datetime

from python_backend_server.database import NAMING_CONVENTION, UTCDateTime
from sqlalchemy import MetaData
from sqlalchemy.ext.asyncio import AsyncAttrs
from sqlalchemy.orm import DeclarativeBase

from app.config import get_service_settings

# e.g. "py_auth" on PostgreSQL; None (the default schema) in SQLite tests.
SCHEMA = get_service_settings().db_schema


class Base(AsyncAttrs, DeclarativeBase):
    metadata = MetaData(schema=SCHEMA, naming_convention=NAMING_CONVENTION)
    type_annotation_map = {datetime: UTCDateTime()}  # noqa: RUF012
