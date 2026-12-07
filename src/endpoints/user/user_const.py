USER_CREATED = "User created"
USER_RETRIEVED = "User retrieved"
USER_LISTED = "Users retrieved"
USER_UPDATED = "User updated"

USER_FIELD_REQUIRED = "{field} cannot be null"
USER_UNKNOWN_ROLE = "Unknown role {role!r}; expected one of {roles}"
USER_ROLES_REQUIRED = "roles must contain at least one role"

USER_NOT_FOUND = "User not found"
USER_NOT_FOUND_CODE = "USER_NOT_FOUND"
USER_EMAIL_TAKEN = "An account with this email already exists"
USER_EMAIL_TAKEN_CODE = "EMAIL_TAKEN"
USER_SELF_LOCKOUT = (
    "You cannot change your own roles or status, or delete yourself, here. "
    "Use /auth/me for your own account."
)
USER_SELF_LOCKOUT_CODE = "SELF_LOCKOUT"
USER_REQUEST_FAILED = "User request failed"
USER_REQUEST_FAILED_CODE = "USER_REQUEST_FAILED"
