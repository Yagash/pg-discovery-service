"""Request field types shared by the auth and user features."""

from typing import Annotated

from pydantic import AfterValidator, EmailStr, Field, StringConstraints

PASSWORD_MIN_LENGTH = 8
# Long enough for passphrases, short enough that hashing stays cheap.
PASSWORD_MAX_LENGTH = 128
FULL_NAME_MAX_LENGTH = 200

# Lowercased so "Alice@Example.com" and "alice@example.com" are one account.
Email = Annotated[EmailStr, Field(max_length=320), AfterValidator(str.lower)]
# Never stripped or otherwise changed: every character counts.
NewPassword = Annotated[str, Field(min_length=PASSWORD_MIN_LENGTH, max_length=PASSWORD_MAX_LENGTH)]
# Checked only against the stored hash, so no length rule beyond the maximum.
Password = Annotated[str, Field(min_length=1, max_length=PASSWORD_MAX_LENGTH)]
FullName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=FULL_NAME_MAX_LENGTH)
]
