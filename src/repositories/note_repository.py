"""Storage for note records.

``InMemoryNoteRepository`` keeps records in process memory. They are
lost on restart and not shared between replicas, so replace it with a
database-backed repository that implements ``NoteRepository`` before
production use. Only ``get_note_repository`` needs to change.
"""

import asyncio
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any, Protocol
from uuid import UUID, uuid4

from fastapi import Request

from schemas.note import Note


class NoteRepository(Protocol):
    async def create(
        self,
        title: str,
        description: str | None,
    ) -> Note: ...

    async def get(
        self,
        note_id: UUID,
    ) -> Note | None: ...

    async def page(
        self,
        limit: int,
        offset: int,
    ) -> tuple[list[Note], int]: ...

    async def update(
        self,
        note_id: UUID,
        changes: Mapping[str, Any],
    ) -> Note | None: ...

    async def delete(
        self,
        note_id: UUID,
    ) -> bool: ...


class InMemoryNoteRepository:
    def __init__(self) -> None:
        self._items: dict[UUID, Note] = {}
        self._lock = asyncio.Lock()

    async def create(
        self,
        title: str,
        description: str | None,
    ) -> Note:
        now = datetime.now(UTC)
        item = Note(
            id=uuid4(),
            title=title,
            description=description,
            created_at=now,
            updated_at=now,
        )
        async with self._lock:
            self._items[item.id] = item
        return item

    async def get(
        self,
        note_id: UUID,
    ) -> Note | None:
        return self._items.get(note_id)

    async def page(
        self,
        limit: int,
        offset: int,
    ) -> tuple[list[Note], int]:
        items = sorted(self._items.values(), key=lambda item: item.created_at)
        return items[offset : offset + limit], len(items)

    async def update(
        self,
        note_id: UUID,
        changes: Mapping[str, Any],
    ) -> Note | None:
        async with self._lock:
            current = self._items.get(note_id)
            if current is None:
                return None
            updated = current.model_copy(update={**changes, "updated_at": datetime.now(UTC)})
            self._items[note_id] = updated
            return updated

    async def delete(
        self,
        note_id: UUID,
    ) -> bool:
        async with self._lock:
            return self._items.pop(note_id, None) is not None


def get_note_repository(
    request: Request,
) -> NoteRepository:
    """FastAPI dependency: one repository per application instance."""
    repository: NoteRepository | None = getattr(
        request.app.state,
        "note_repository",
        None,
    )
    if repository is None:
        repository = InMemoryNoteRepository()
        request.app.state.note_repository = repository
    return repository
