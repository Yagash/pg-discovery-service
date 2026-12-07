from collections.abc import Callable
from typing import Any

import httpx
import jwt
import pytest
from fastapi import FastAPI
from python_backend_server.testing import async_test_client

from app.create_server import create_server
from app.tokens import TokenSigner

from .auth_const import (
    AUTH_ACCOUNT_UNAVAILABLE_CODE,
    AUTH_EMAIL_TAKEN_CODE,
    AUTH_INVALID_CREDENTIALS,
    AUTH_INVALID_CREDENTIALS_CODE,
    AUTH_WRONG_PASSWORD_CODE,
)

BASE = "/api/v1/auth"
PASSWORD = "correct-horse-battery"

pytestmark = pytest.mark.anyio


@pytest.fixture
def app() -> FastAPI:
    return create_server()


async def _register(client: httpx.AsyncClient, **body: Any) -> dict[str, Any]:
    payload = {"email": "alice@example.com", "password": PASSWORD, "full_name": "Alice", **body}
    response = await client.post(f"{BASE}/register", json=payload)
    assert response.status_code == 201, response.text
    data: dict[str, Any] = response.json()["data"]
    return data


async def _login(
    client: httpx.AsyncClient, email: str = "alice@example.com", password: str = PASSWORD
) -> httpx.Response:
    return await client.post(f"{BASE}/login", json={"email": email, "password": password})


async def _auth(client: httpx.AsyncClient, **login: str) -> dict[str, str]:
    response = await _login(client, **login)
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['data']['access_token']}"}


# Register ---------------------------------------------------------------------


async def test_register_creates_a_viewer(app: FastAPI) -> None:
    async with async_test_client(app) as client:
        user = await _register(client, email="  Alice@Example.COM ".strip())
    assert user["email"] == "alice@example.com"
    assert user["full_name"] == "Alice"
    assert user["roles"] == ["viewer"]
    assert user["is_active"] is True
    assert "password" not in user
    assert "password_hash" not in user


async def test_register_duplicate_email_ignores_case(app: FastAPI) -> None:
    async with async_test_client(app) as client:
        await _register(client)
        response = await client.post(
            f"{BASE}/register", json={"email": "ALICE@example.com", "password": PASSWORD}
        )
    assert response.status_code == 409
    assert response.json()["error_code"] == AUTH_EMAIL_TAKEN_CODE


@pytest.mark.parametrize(
    "body",
    [
        {"email": "not-an-email", "password": PASSWORD},
        {"email": "a@example.com", "password": "short"},
        {"email": "a@example.com", "password": "x" * 129},
        {"email": "a@example.com"},
        {"email": "a@example.com", "password": PASSWORD, "roles": ["admin"]},
    ],
)
async def test_register_validation(app: FastAPI, body: dict[str, Any]) -> None:
    async with async_test_client(app) as client:
        response = await client.post(f"{BASE}/register", json=body)
    assert response.status_code == 422


# Login ------------------------------------------------------------------------


async def test_login_issues_a_token_for_the_user(app: FastAPI, signer: TokenSigner) -> None:
    async with async_test_client(app) as client:
        user = await _register(client)
        response = await _login(client, email="ALICE@example.com")
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["token_type"] == "bearer"
    assert data["expires_in"] == signer.ttl_seconds
    header = jwt.get_unverified_header(data["access_token"])
    claims = jwt.decode(data["access_token"], options={"verify_signature": False})
    assert (header["typ"], header["kid"]) == ("at+jwt", signer.kid)
    assert (claims["sub"], claims["roles"]) == (user["id"], ["viewer"])


@pytest.mark.parametrize(
    ("email", "password"),
    [("alice@example.com", "wrong-password"), ("nobody@example.com", PASSWORD)],
)
async def test_login_failures_look_the_same(app: FastAPI, email: str, password: str) -> None:
    async with async_test_client(app) as client:
        await _register(client)
        response = await _login(client, email=email, password=password)
    assert response.status_code == 401
    body = response.json()
    assert (body["message"], body["error_code"]) == (
        AUTH_INVALID_CREDENTIALS,
        AUTH_INVALID_CREDENTIALS_CODE,
    )


async def test_disabled_account_cannot_log_in_or_use_its_token(
    app: FastAPI, admin_headers: dict[str, str]
) -> None:
    async with async_test_client(app) as client:
        user = await _register(client)
        headers = await _auth(client)
        disabled = await client.patch(
            f"/api/v1/users/{user['id']}", json={"is_active": False}, headers=admin_headers
        )
        login = await _login(client)
        me = await client.get(f"{BASE}/me", headers=headers)
    assert disabled.status_code == 200
    assert login.status_code == 401
    assert me.status_code == 401
    assert me.json()["error_code"] == AUTH_ACCOUNT_UNAVAILABLE_CODE


# Me ---------------------------------------------------------------------------


async def test_me_returns_the_account_and_records_the_login(app: FastAPI) -> None:
    async with async_test_client(app) as client:
        user = await _register(client)
        headers = await _auth(client)
        response = await client.get(f"{BASE}/me", headers=headers)
    assert response.status_code == 200
    data = response.json()["data"]
    assert (data["id"], data["email"]) == (user["id"], "alice@example.com")
    assert data["last_login_at"] is not None


async def test_me_requires_a_token(app: FastAPI) -> None:
    async with async_test_client(app) as client:
        response = await client.get(f"{BASE}/me")
    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"].startswith("Bearer")


async def test_me_with_a_valid_token_for_an_unknown_user(
    app: FastAPI, token_headers: Callable[..., dict[str, str]]
) -> None:
    async with async_test_client(app, headers=token_headers("viewer")) as client:
        response = await client.get(f"{BASE}/me")
    assert response.status_code == 401
    assert response.json()["error_code"] == AUTH_ACCOUNT_UNAVAILABLE_CODE


async def test_token_signed_by_another_key_is_rejected(app: FastAPI) -> None:
    from cryptography.hazmat.primitives.asymmetric import rsa

    stranger = TokenSigner(
        rsa.generate_private_key(public_exponent=65537, key_size=2048),
        issuer="https://auth.test",
        audience="python-stater-template",
        ttl_seconds=900,
    )
    headers = {"Authorization": f"Bearer {stranger.issue('someone', ['admin'])}"}
    async with async_test_client(app, headers=headers) as client:
        response = await client.get(f"{BASE}/me")
    assert response.status_code == 401


async def test_update_me(app: FastAPI) -> None:
    async with async_test_client(app) as client:
        await _register(client)
        await _register(client, email="bob@example.com")
        headers = await _auth(client)
        renamed = await client.patch(
            f"{BASE}/me",
            json={"full_name": "Alice B", "email": "Alice2@example.com"},
            headers=headers,
        )
        taken = await client.patch(f"{BASE}/me", json={"email": "bob@example.com"}, headers=headers)
        null_email = await client.patch(f"{BASE}/me", json={"email": None}, headers=headers)
        roles = await client.patch(f"{BASE}/me", json={"roles": ["admin"]}, headers=headers)
        empty = await client.patch(f"{BASE}/me", json={}, headers=headers)
    assert renamed.status_code == 200
    assert (renamed.json()["data"]["full_name"], renamed.json()["data"]["email"]) == (
        "Alice B",
        "alice2@example.com",
    )
    assert taken.status_code == 409
    assert null_email.status_code == 422
    assert roles.status_code == 422  # users cannot grant themselves roles
    assert empty.status_code == 422


async def test_change_password(app: FastAPI) -> None:
    new_password = "a-brand-new-passphrase"
    async with async_test_client(app) as client:
        await _register(client)
        headers = await _auth(client)
        wrong = await client.post(
            f"{BASE}/me/password",
            json={"current_password": "nope", "new_password": new_password},
            headers=headers,
        )
        changed = await client.post(
            f"{BASE}/me/password",
            json={"current_password": PASSWORD, "new_password": new_password},
            headers=headers,
        )
        old_login = await _login(client)
        new_login = await _login(client, password=new_password)
    assert wrong.status_code == 400
    assert wrong.json()["error_code"] == AUTH_WRONG_PASSWORD_CODE
    assert changed.status_code == 204
    assert old_login.status_code == 401
    assert new_login.status_code == 200


async def test_delete_me(app: FastAPI) -> None:
    async with async_test_client(app) as client:
        await _register(client)
        headers = await _auth(client)
        deleted = await client.delete(f"{BASE}/me", headers=headers)
        me = await client.get(f"{BASE}/me", headers=headers)
        login = await _login(client)
        again = await _register(client)  # the email is free again
    assert deleted.status_code == 204
    assert me.status_code == 401
    assert login.status_code == 401
    assert again["email"] == "alice@example.com"


# JWKS -------------------------------------------------------------------------


async def test_jwks_publishes_only_the_public_key(app: FastAPI, signer: TokenSigner) -> None:
    async with async_test_client(app) as client:
        response = await client.get(f"{BASE}/jwks.json")
    assert response.status_code == 200
    (key,) = response.json()["keys"]
    assert (key["kid"], key["alg"], key["kty"]) == (signer.kid, "RS256", "RSA")
    assert not {"d", "p", "q", "dp", "dq", "qi"} & key.keys()
