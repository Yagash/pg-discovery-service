"""Routes for note records.

Only paths, methods, dependencies, schemas and status codes belong here.
"""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from python_backend_server.auth import require_permission
from python_backend_server.core import (
    STANDARD_ERROR_RESPONSES,
    Page,
    PageParams,
    SuccessResponse,
)

from app.security import MANAGE_NOTES, READ_NOTES
from schemas.note import Note
from services.note_service import (
    NoteService,
    get_note_service,
)

from .note_handler import (
    create_note_handler,
    delete_note_handler,
    get_note_handler,
    list_note_handler,
    update_note_handler,
)
from .note_validator import (
    CreateNoteRequest,
    UpdateNoteRequest,
)

router = APIRouter(
    prefix="/notes",
    tags=["Notes"],
)

ServiceDep = Annotated[
    NoteService,
    Depends(get_note_service),
]
CAN_READ = [Depends(require_permission(READ_NOTES))]
CAN_MANAGE = [Depends(require_permission(MANAGE_NOTES))]


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=SuccessResponse[Note],
    responses=STANDARD_ERROR_RESPONSES,
    summary="Create a note",
    dependencies=CAN_MANAGE,
)
async def create_note(
    payload: CreateNoteRequest,
    service: ServiceDep,
) -> SuccessResponse[Note]:
    return await create_note_handler(
        payload,
        service,
    )


@router.get(
    "",
    response_model=SuccessResponse[Page[Note]],
    responses=STANDARD_ERROR_RESPONSES,
    summary="List note records",
    dependencies=CAN_READ,
)
async def list_note(
    params: Annotated[PageParams, Query()],
    service: ServiceDep,
) -> SuccessResponse[Page[Note]]:
    return await list_note_handler(
        params,
        service,
    )


@router.get(
    "/{note_id}",
    response_model=SuccessResponse[Note],
    responses=STANDARD_ERROR_RESPONSES,
    summary="Get a note",
    dependencies=CAN_READ,
)
async def get_note(
    note_id: UUID,
    service: ServiceDep,
) -> SuccessResponse[Note]:
    return await get_note_handler(
        note_id,
        service,
    )


@router.patch(
    "/{note_id}",
    response_model=SuccessResponse[Note],
    responses=STANDARD_ERROR_RESPONSES,
    summary="Update a note",
    dependencies=CAN_MANAGE,
)
async def update_note(
    note_id: UUID,
    payload: UpdateNoteRequest,
    service: ServiceDep,
) -> SuccessResponse[Note]:
    return await update_note_handler(
        note_id,
        payload,
        service,
    )


@router.delete(
    "/{note_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=STANDARD_ERROR_RESPONSES,
    summary="Delete a note",
    dependencies=CAN_MANAGE,
)
async def delete_note(
    note_id: UUID,
    service: ServiceDep,
) -> None:
    await delete_note_handler(
        note_id,
        service,
    )
