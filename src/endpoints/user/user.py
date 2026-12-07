"""Routes for user administration (admins only).

Only paths, methods, dependencies, schemas and status codes belong here.
"""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from python_backend_server.auth import Principal, require_permission
from python_backend_server.core import (
    STANDARD_ERROR_RESPONSES,
    Page,
    PageParams,
    SuccessResponse,
)

from app.security import MANAGE_USERS, READ_USERS
from schemas.user import User
from services.user_service import UserService, get_user_service

from .user_handler import (
    create_user_handler,
    delete_user_handler,
    get_user_handler,
    list_user_handler,
    update_user_handler,
)
from .user_validator import CreateUserRequest, UpdateUserRequest

router = APIRouter(
    prefix="/users",
    tags=["Users"],
)

ServiceDep = Annotated[UserService, Depends(get_user_service)]
CanRead = Annotated[Principal, Depends(require_permission(READ_USERS))]
CanManage = Annotated[Principal, Depends(require_permission(MANAGE_USERS))]


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=SuccessResponse[User],
    responses=STANDARD_ERROR_RESPONSES,
    summary="Create a user",
)
async def create_user(
    _: CanManage, payload: CreateUserRequest, service: ServiceDep
) -> SuccessResponse[User]:
    return await create_user_handler(payload, service)


@router.get(
    "",
    response_model=SuccessResponse[Page[User]],
    responses=STANDARD_ERROR_RESPONSES,
    summary="List users",
)
async def list_user(
    _: CanRead, params: Annotated[PageParams, Query()], service: ServiceDep
) -> SuccessResponse[Page[User]]:
    return await list_user_handler(params, service)


@router.get(
    "/{user_id}",
    response_model=SuccessResponse[User],
    responses=STANDARD_ERROR_RESPONSES,
    summary="Get a user",
)
async def get_user(_: CanRead, user_id: UUID, service: ServiceDep) -> SuccessResponse[User]:
    return await get_user_handler(user_id, service)


@router.patch(
    "/{user_id}",
    response_model=SuccessResponse[User],
    responses=STANDARD_ERROR_RESPONSES,
    summary="Update a user",
)
async def update_user(
    principal: CanManage, user_id: UUID, payload: UpdateUserRequest, service: ServiceDep
) -> SuccessResponse[User]:
    return await update_user_handler(principal, user_id, payload, service)


@router.delete(
    "/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=STANDARD_ERROR_RESPONSES,
    summary="Delete a user",
)
async def delete_user(principal: CanManage, user_id: UUID, service: ServiceDep) -> None:
    await delete_user_handler(principal, user_id, service)
