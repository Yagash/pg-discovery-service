"""This service's roles and the permissions they grant.

Access tokens carry roles; endpoints check permissions, so roles can change
without touching route code. A user's roles are stored in ``users.roles``.
"""

from python_backend_server.auth import RBACPolicy

READ_NOTES = "ReadNotes"
MANAGE_NOTES = "ManageNotes"
READ_USERS = "ReadUsers"
MANAGE_USERS = "ManageUsers"

ROLE_VIEWER = "viewer"
ROLE_EDITOR = "editor"
ROLE_ADMIN = "admin"

ROLE_PERMISSIONS: dict[str, set[str]] = {
    ROLE_VIEWER: {READ_NOTES},
    ROLE_EDITOR: {READ_NOTES, MANAGE_NOTES},
    ROLE_ADMIN: {READ_NOTES, MANAGE_NOTES, READ_USERS, MANAGE_USERS},
}
ROLES = frozenset(ROLE_PERMISSIONS)
# Roles given to people who sign up through POST /auth/register.
DEFAULT_ROLES = (ROLE_VIEWER,)

RBAC = RBACPolicy(ROLE_PERMISSIONS)
