from typing import Self

from pydantic import Field, model_validator
from python_backend_server.core import NonEmptyStr, PartialUpdateModel, RequestModel

from .note_const import (
    NOTE_DESCRIPTION_MAX_LENGTH,
    NOTE_TITLE_MAX_LENGTH,
    NOTE_TITLE_REQUIRED,
)


class CreateNoteRequest(RequestModel):
    title: NonEmptyStr = Field(
        max_length=NOTE_TITLE_MAX_LENGTH,
    )
    description: str | None = Field(
        default=None,
        max_length=NOTE_DESCRIPTION_MAX_LENGTH,
    )


class UpdateNoteRequest(PartialUpdateModel):
    title: NonEmptyStr | None = Field(
        default=None,
        max_length=NOTE_TITLE_MAX_LENGTH,
    )
    description: str | None = Field(
        default=None,
        max_length=NOTE_DESCRIPTION_MAX_LENGTH,
    )

    @model_validator(mode="after")
    def _title_not_null(self) -> Self:
        if "title" in self.model_fields_set and self.title is None:
            raise ValueError(NOTE_TITLE_REQUIRED)
        return self
