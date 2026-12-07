"""Routes for signing up, signing in and managing the caller's own account.

Only paths, methods, dependencies, schemas and status codes belong here.
"""

from typing import Annotated, Any

from fastapi import APIRouter, Depends, status
from python_backend_server.auth import PrincipalDep
from python_backend_server.core import STANDARD_ERROR_RESPONSES, SuccessResponse

from app.tokens import TokenSigner, get_token_signer
from schemas.auth import AccessToken
from schemas.user import User
from services.user_service import UserService, get_user_service

from .auth_handler import (
    change_password_handler,
    delete_me_handler,
    get_me_handler,
    login_handler,
    register_handler,
    update_me_handler,
)
from .auth_validator import ChangePasswordRequest, LoginRequest, RegisterRequest, UpdateMeRequest

router = APIRouter(
    prefix="/auth",
    tags=["Auth"],
)

ServiceDep = Annotated[UserService, Depends(get_user_service)]
SignerDep = Annotated[TokenSigner, Depends(get_token_signer)]


@router.post(
    "/register",
    status_code=status.HTTP_201_CREATED,
    response_model=SuccessResponse[User],
    responses=STANDARD_ERROR_RESPONSES,
    summary="Create an account",
)
async def register(payload: RegisterRequest, service: ServiceDep) -> SuccessResponse[User]:
    return await register_handler(payload, service)


@router.post(
    "/login",
    response_model=SuccessResponse[AccessToken],
    responses=STANDARD_ERROR_RESPONSES,
    summary="Sign in and get an access token",
)
async def login(
    payload: LoginRequest, service: ServiceDep, signer: SignerDep
) -> SuccessResponse[AccessToken]:
    return await login_handler(payload, service, signer)


@router.get(
    "/me",
    response_model=SuccessResponse[User],
    responses=STANDARD_ERROR_RESPONSES,
    summary="Get the current user",
)
async def get_me(principal: PrincipalDep, service: ServiceDep) -> SuccessResponse[User]:
    return await get_me_handler(principal, service)


@router.patch(
    "/me",
    response_model=SuccessResponse[User],
    responses=STANDARD_ERROR_RESPONSES,
    summary="Update the current user",
)
async def update_me(
    principal: PrincipalDep, payload: UpdateMeRequest, service: ServiceDep
) -> SuccessResponse[User]:
    return await update_me_handler(principal, payload, service)


@router.post(
    "/me/password",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=STANDARD_ERROR_RESPONSES,
    summary="Change the current user's password",
)
async def change_password(
    principal: PrincipalDep, payload: ChangePasswordRequest, service: ServiceDep
) -> None:
    await change_password_handler(principal, payload, service)


@router.delete(
    "/me",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=STANDARD_ERROR_RESPONSES,
    summary="Delete the current user's account",
)
async def delete_me(principal: PrincipalDep, service: ServiceDep) -> None:
    await delete_me_handler(principal, service)


@router.get(
    "/jwks.json",
    summary="Public keys that verify access tokens",
)
async def jwks(signer: SignerDep) -> dict[str, Any]:
    return signer.jwks
