"""Business schemas for note records."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class Note(BaseModel):
    id: UUID
    title: str
    description: str | None = None
    created_at: datetime
    updated_at: datetime
