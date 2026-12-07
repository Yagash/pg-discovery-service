"""Request orchestration and error translation for user administration."""

from collections.abc import Iterator
from contextlib import contextmanager
from uuid import UUID

from python_backend_server.auth import Principal
from python_backend_server.core import (
    AppException,
    ConflictError,
    InternalServerError,
    NotFoundError,
    Page,
    PageParams,
    SuccessResponse,
    report_error,
    success_response,
)

from schemas.user import User
from services.user_service import EmailTakenError, UserNotFoundError, UserService

from .user_const import (
    USER_CREATED,
    USER_EMAIL_TAKEN,
    USER_EMAIL_TAKEN_CODE,
    USER_LISTED,
    USER_NOT_FOUND,
    USER_NOT_FOUND_CODE,
    USER_REQUEST_FAILED,
    USER_REQUEST_FAILED_CODE,
    USER_RETRIEVED,
    USER_SELF_LOCKOUT,
    USER_SELF_LOCKOUT_CODE,
    USER_UPDATED,
)
from .user_validator import CreateUserRequest, UpdateUserRequest


@contextmanager
def _translate_errors(operation: str) -> Iterator[None]:
    try:
        yield
    except UserNotFoundError as error:
        raise NotFoundError(USER_NOT_FOUND, error_code=USER_NOT_FOUND_CODE) from error
    except EmailTakenError as error:
        raise ConflictError(USER_EMAIL_TAKEN, error_code=USER_EMAIL_TAKEN_CODE) from error
    except AppException:
        raise
    except Exception as error:
        report_error(error, feature="user", operation=operation)
        raise InternalServerError(
            USER_REQUEST_FAILED, error_code=USER_REQUEST_FAILED_CODE
        ) from error


def _refuse_self_lockout(principal: Principal, user_id: UUID) -> None:
    """An admin cannot remove their own access, so the last admin cannot lock everyone out."""
    if principal.subject == str(user_id):
        raise ConflictError(USER_SELF_LOCKOUT, error_code=USER_SELF_LOCKOUT_CODE)


async def create_user_handler(
    payload: CreateUserRequest, service: UserService
) -> SuccessResponse[User]:
    with _translate_errors("create"):
        user = await service.create(
            payload.email,
            payload.password,
            payload.full_name,
            roles=payload.roles,
            is_active=payload.is_active,
        )
    return success_response(user, message=USER_CREATED)


async def list_user_handler(
    params: PageParams, service: UserService
) -> SuccessResponse[Page[User]]:
    with _translate_errors("list"):
        items, total = await service.page(params.limit, params.offset)
    page = Page[User](items=items, total=total, limit=params.limit, offset=params.offset)
    return success_response(page, message=USER_LISTED)


async def get_user_handler(user_id: UUID, service: UserService) -> SuccessResponse[User]:
    with _translate_errors("get"):
        user = await service.get(user_id)
    return success_response(user, message=USER_RETRIEVED)


async def update_user_handler(
    principal: Principal, user_id: UUID, payload: UpdateUserRequest, service: UserService
) -> SuccessResponse[User]:
    changes = payload.model_dump(exclude_unset=True)
    if {"roles", "is_active"} & changes.keys():
        _refuse_self_lockout(principal, user_id)
    with _translate_errors("update"):
        user = await service.update(user_id, changes)
    return success_response(user, message=USER_UPDATED)


async def delete_user_handler(principal: Principal, user_id: UUID, service: UserService) -> None:
    _refuse_self_lockout(principal, user_id)
    with _translate_errors("delete"):
        await service.delete(user_id)
