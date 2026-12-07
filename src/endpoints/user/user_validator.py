from typing import Annotated, Self

from pydantic import AfterValidator, model_validator
from python_backend_server.core import PartialUpdateModel, RequestModel

from app.fields import Email, FullName, NewPassword
from app.security import DEFAULT_ROLES, ROLES

from .user_const import USER_FIELD_REQUIRED, USER_ROLES_REQUIRED, USER_UNKNOWN_ROLE


def _known_roles(roles: list[str]) -> list[str]:
    if not roles:
        raise ValueError(USER_ROLES_REQUIRED)
    for role in roles:
        if role not in ROLES:
            raise ValueError(USER_UNKNOWN_ROLE.format(role=role, roles=sorted(ROLES)))
    return sorted(set(roles))


Roles = Annotated[list[str], AfterValidator(_known_roles)]


class CreateUserRequest(RequestModel):
    email: Email
    password: NewPassword
    full_name: FullName | None = None
    roles: Roles = list(DEFAULT_ROLES)  # noqa: RUF012
    is_active: bool = True


class UpdateUserRequest(PartialUpdateModel):
    email: Email | None = None
    full_name: FullName | None = None
    roles: Roles | None = None
    is_active: bool | None = None
    # Sets a new password without the old one (e.g. an admin-assisted reset).
    password: NewPassword | None = None

    @model_validator(mode="after")
    def _required_not_null(self) -> Self:
        for field in ("email", "roles", "is_active", "password"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(USER_FIELD_REQUIRED.format(field=field))
        return self
