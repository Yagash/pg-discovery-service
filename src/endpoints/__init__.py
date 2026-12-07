from .auth import router as auth_router
from .note import router as note_router
from .user import router as user_router

ENDPOINT_ROUTERS = [
    auth_router,
    user_router,
    note_router,
]
