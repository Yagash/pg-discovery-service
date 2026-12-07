"""Request orchestration and error translation for sign-up, sign-in and the caller's account."""

from collections.abc import Iterator
from contextlib import contextmanager
from uuid import UUID

from python_backend_server.auth import Principal
from python_backend_server.core import (
    AppException,
    BadRequestError,
    ConflictError,
    InternalServerError,
    SuccessResponse,
    UnauthorizedError,
    report_error,
    success_response,
)

from app.tokens import TokenSigner
from schemas.auth import AccessToken
from schemas.user import User
from services.user_service import (
    EmailTakenError,
    InvalidCredentialsError,
    UserNotFoundError,
    UserService,
    WrongPasswordError,
)

from .auth_const import (
    AUTH_ACCOUNT_UNAVAILABLE,
    AUTH_ACCOUNT_UNAVAILABLE_CODE,
    AUTH_EMAIL_TAKEN,
    AUTH_EMAIL_TAKEN_CODE,
    AUTH_INVALID_CREDENTIALS,
    AUTH_INVALID_CREDENTIALS_CODE,
    AUTH_LOGGED_IN,
    AUTH_ME_RETRIEVED,
    AUTH_ME_UPDATED,
    AUTH_REGISTERED,
    AUTH_REQUEST_FAILED,
    AUTH_REQUEST_FAILED_CODE,
    AUTH_WRONG_PASSWORD,
    AUTH_WRONG_PASSWORD_CODE,
)
from .auth_validator import ChangePasswordRequest, LoginRequest, RegisterRequest, UpdateMeRequest


def _account_unavailable() -> UnauthorizedError:
    return UnauthorizedError(AUTH_ACCOUNT_UNAVAILABLE, error_code=AUTH_ACCOUNT_UNAVAILABLE_CODE)


@contextmanager
def _translate_errors(operation: str) -> Iterator[None]:
    try:
        yield
    except EmailTakenError as error:
        raise ConflictError(AUTH_EMAIL_TAKEN, error_code=AUTH_EMAIL_TAKEN_CODE) from error
    except InvalidCredentialsError as error:
        raise UnauthorizedError(
            AUTH_INVALID_CREDENTIALS, error_code=AUTH_INVALID_CREDENTIALS_CODE
        ) from error
    except WrongPasswordError as error:
        raise BadRequestError(AUTH_WRONG_PASSWORD, error_code=AUTH_WRONG_PASSWORD_CODE) from error
    except UserNotFoundError as error:
        raise _account_unavailable() from error
    except AppException:
        raise
    except Exception as error:
        report_error(error, feature="auth", operation=operation)
        raise InternalServerError(
            AUTH_REQUEST_FAILED, error_code=AUTH_REQUEST_FAILED_CODE
        ) from error


async def _caller_id(principal: Principal, service: UserService) -> UUID:
    """The caller's user ID, if the account still exists and is active.

    Access tokens stay valid until they expire, so a deleted or disabled
    account is refused here rather than trusted on the token alone.
    """
    try:
        user_id = UUID(principal.subject)
    except ValueError:
        raise _account_unavailable() from None
    if await service.get_active(user_id) is None:
        raise _account_unavailable()
    return user_id


async def register_handler(payload: RegisterRequest, service: UserService) -> SuccessResponse[User]:
    with _translate_errors("register"):
        user = await service.register(payload.email, payload.password, payload.full_name)
    return success_response(user, message=AUTH_REGISTERED)


async def login_handler(
    payload: LoginRequest, service: UserService, signer: TokenSigner
) -> SuccessResponse[AccessToken]:
    with _translate_errors("login"):
        user = await service.authenticate(payload.email, payload.password)
    token = AccessToken(
        access_token=signer.issue(str(user.id), user.roles),
        expires_in=signer.ttl_seconds,
    )
    return success_response(token, message=AUTH_LOGGED_IN)


async def get_me_handler(principal: Principal, service: UserService) -> SuccessResponse[User]:
    with _translate_errors("get_me"):
        user = await service.get(await _caller_id(principal, service))
    return success_response(user, message=AUTH_ME_RETRIEVED)


async def update_me_handler(
    principal: Principal, payload: UpdateMeRequest, service: UserService
) -> SuccessResponse[User]:
    with _translate_errors("update_me"):
        user_id = await _caller_id(principal, service)
        user = await service.update(user_id, payload.model_dump(exclude_unset=True))
    return success_response(user, message=AUTH_ME_UPDATED)


async def change_password_handler(
    principal: Principal, payload: ChangePasswordRequest, service: UserService
) -> None:
    with _translate_errors("change_password"):
        user_id = await _caller_id(principal, service)
        await service.change_password(user_id, payload.current_password, payload.new_password)


async def delete_me_handler(principal: Principal, service: UserService) -> None:
    with _translate_errors("delete_me"):
        await service.delete(await _caller_id(principal, service))
