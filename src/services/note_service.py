"""Business logic for note records. Knows nothing about HTTP."""

from collections.abc import Mapping
from typing import Annotated, Any
from uuid import UUID

from fastapi import Depends

from repositories.note_repository import (
    NoteRepository,
    get_note_repository,
)
from schemas.note import Note


class NoteNotFoundError(Exception):
    def __init__(
        self,
        note_id: UUID,
    ) -> None:
        super().__init__(
            f"Note {note_id} not found",
        )
        self.note_id = note_id


class NoteService:
    def __init__(
        self,
        repository: NoteRepository,
    ) -> None:
        self._repository = repository

    async def create(
        self,
        title: str,
        description: str | None,
    ) -> Note:
        return await self._repository.create(title, description)

    async def get(
        self,
        note_id: UUID,
    ) -> Note:
        item = await self._repository.get(note_id)
        if item is None:
            raise NoteNotFoundError(note_id)
        return item

    async def page(
        self,
        limit: int,
        offset: int,
    ) -> tuple[list[Note], int]:
        return await self._repository.page(limit, offset)

    async def update(
        self,
        note_id: UUID,
        changes: Mapping[str, Any],
    ) -> Note:
        item = await self._repository.update(note_id, changes)
        if item is None:
            raise NoteNotFoundError(note_id)
        return item

    async def delete(
        self,
        note_id: UUID,
    ) -> None:
        if not await self._repository.delete(note_id):
            raise NoteNotFoundError(note_id)


def get_note_service(
    repository: Annotated[
        NoteRepository,
        Depends(get_note_repository),
    ],
) -> NoteService:
    """FastAPI dependency. Override it in tests with ``app.dependency_overrides``."""
    return NoteService(repository)
