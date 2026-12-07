from typing import Self

from pydantic import model_validator
from python_backend_server.core import PartialUpdateModel, RequestModel

from app.fields import Email, FullName, NewPassword, Password

from .auth_const import AUTH_EMAIL_REQUIRED


class RegisterRequest(RequestModel):
    email: Email
    password: NewPassword
    full_name: FullName | None = None


class LoginRequest(RequestModel):
    email: Email
    password: Password


class UpdateMeRequest(PartialUpdateModel):
    """Profile fields a user may change. Roles and status are for admins only."""

    email: Email | None = None
    full_name: FullName | None = None

    @model_validator(mode="after")
    def _email_not_null(self) -> Self:
        if "email" in self.model_fields_set and self.email is None:
            raise ValueError(AUTH_EMAIL_REQUIRED)
        return self


class ChangePasswordRequest(RequestModel):
    current_password: Password
    new_password: NewPassword
