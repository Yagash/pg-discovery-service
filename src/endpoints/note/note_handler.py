"""Request orchestration and error translation for note records."""

from collections.abc import Iterator
from contextlib import contextmanager
from uuid import UUID

from python_backend_server.core import (
    AppException,
    InternalServerError,
    NotFoundError,
    Page,
    PageParams,
    SuccessResponse,
    report_error,
    success_response,
)

from schemas.note import Note
from services.note_service import (
    NoteNotFoundError,
    NoteService,
)

from .note_const import (
    NOTE_CREATED,
    NOTE_LISTED,
    NOTE_NOT_FOUND,
    NOTE_NOT_FOUND_CODE,
    NOTE_REQUEST_FAILED,
    NOTE_REQUEST_FAILED_CODE,
    NOTE_RETRIEVED,
    NOTE_UPDATED,
)
from .note_validator import (
    CreateNoteRequest,
    UpdateNoteRequest,
)


@contextmanager
def _translate_errors(operation: str) -> Iterator[None]:
    try:
        yield
    except NoteNotFoundError as error:
        raise NotFoundError(
            NOTE_NOT_FOUND,
            error_code=NOTE_NOT_FOUND_CODE,
        ) from error
    except AppException:
        raise
    except Exception as error:
        report_error(error, feature="note", operation=operation)
        raise InternalServerError(
            NOTE_REQUEST_FAILED,
            error_code=NOTE_REQUEST_FAILED_CODE,
        ) from error


async def create_note_handler(
    payload: CreateNoteRequest,
    service: NoteService,
) -> SuccessResponse[Note]:
    with _translate_errors("create"):
        item = await service.create(payload.title, payload.description)
    return success_response(item, message=NOTE_CREATED)


async def list_note_handler(
    params: PageParams,
    service: NoteService,
) -> SuccessResponse[Page[Note]]:
    with _translate_errors("list"):
        items, total = await service.page(params.limit, params.offset)
    page = Page[Note](
        items=items,
        total=total,
        limit=params.limit,
        offset=params.offset,
    )
    return success_response(page, message=NOTE_LISTED)


async def get_note_handler(
    note_id: UUID,
    service: NoteService,
) -> SuccessResponse[Note]:
    with _translate_errors("get"):
        item = await service.get(note_id)
    return success_response(item, message=NOTE_RETRIEVED)


async def update_note_handler(
    note_id: UUID,
    payload: UpdateNoteRequest,
    service: NoteService,
) -> SuccessResponse[Note]:
    with _translate_errors("update"):
        item = await service.update(
            note_id,
            payload.model_dump(exclude_unset=True),
        )
    return success_response(item, message=NOTE_UPDATED)


async def delete_note_handler(
    note_id: UUID,
    service: NoteService,
) -> None:
    with _translate_errors("delete"):
        await service.delete(note_id)
