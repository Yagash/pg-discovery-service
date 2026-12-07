"""Shared FastAPI dependencies for this service."""

from typing import Annotated, cast

from fastapi import Depends, Request
from python_backend_server.core import Settings


def get_app_settings(request: Request) -> Settings:
    """The validated settings the application was created with."""
    return cast(Settings, request.app.state.settings)


SettingsDep = Annotated[Settings, Depends(get_app_settings)]
