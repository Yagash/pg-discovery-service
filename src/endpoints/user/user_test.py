from collections.abc import Callable
from typing import Any
from uuid import uuid4

import httpx
import pytest
from fastapi import FastAPI
from python_backend_server.testing import async_test_client

from app.create_server import create_server

from .user_const import USER_EMAIL_TAKEN_CODE, USER_NOT_FOUND_CODE, USER_SELF_LOCKOUT_CODE

URL = "/api/v1/users"
PASSWORD = "correct-horse-battery"

pytestmark = pytest.mark.anyio


@pytest.fixture
def app() -> FastAPI:
    return create_server()


async def _create(client: httpx.AsyncClient, **body: Any) -> dict[str, Any]:
    payload = {"email": "bob@example.com", "password": PASSWORD, **body}
    response = await client.post(URL, json=payload)
    assert response.status_code == 201, response.text
    data: dict[str, Any] = response.json()["data"]
    return data


async def test_create_with_roles(app: FastAPI, admin_headers: dict[str, str]) -> None:
    async with async_test_client(app, headers=admin_headers) as client:
        user = await _create(client, roles=["editor", "viewer", "editor"], full_name="Bob")
        login = await client.post(
            "/api/v1/auth/login", json={"email": "bob@example.com", "password": PASSWORD}
        )
    assert user["roles"] == ["editor", "viewer"]
    assert user["full_name"] == "Bob"
    assert login.status_code == 200


async def test_create_defaults_to_viewer(app: FastAPI, admin_headers: dict[str, str]) -> None:
    async with async_test_client(app, headers=admin_headers) as client:
        user = await _create(client)
    assert user["roles"] == ["viewer"]


async def test_create_duplicate_email(app: FastAPI, admin_headers: dict[str, str]) -> None:
    async with async_test_client(app, headers=admin_headers) as client:
        await _create(client)
        response = await client.post(URL, json={"email": "BOB@example.com", "password": PASSWORD})
    assert response.status_code == 409
    assert response.json()["error_code"] == USER_EMAIL_TAKEN_CODE


@pytest.mark.parametrize(
    "body",
    [
        {"email": "x@example.com", "password": PASSWORD, "roles": ["superuser"]},
        {"email": "x@example.com", "password": PASSWORD, "roles": []},
        {"email": "x@example.com", "password": "short"},
        {"email": "x@example.com", "password": PASSWORD, "password_hash": "x"},
    ],
)
async def test_create_validation(
    app: FastAPI, admin_headers: dict[str, str], body: dict[str, Any]
) -> None:
    async with async_test_client(app, headers=admin_headers) as client:
        response = await client.post(URL, json=body)
    assert response.status_code == 422


async def test_get_and_list(app: FastAPI, admin_headers: dict[str, str]) -> None:
    async with async_test_client(app, headers=admin_headers) as client:
        for name in ("a", "b", "c"):
            created = await _create(client, email=f"{name}@example.com")
        page = (await client.get(URL, params={"limit": 2, "offset": 1})).json()["data"]
        one = await client.get(f"{URL}/{created['id']}")
    assert [item["email"] for item in page["items"]] == ["b@example.com", "c@example.com"]
    assert page["total"] == 3
    assert one.json()["data"] == created


async def test_update(app: FastAPI, admin_headers: dict[str, str]) -> None:
    async with async_test_client(app, headers=admin_headers) as client:
        user = await _create(client)
        response = await client.patch(
            f"{URL}/{user['id']}", json={"roles": ["admin"], "password": "reset-passphrase-1"}
        )
        login = await client.post(
            "/api/v1/auth/login",
            json={"email": "bob@example.com", "password": "reset-passphrase-1"},
        )
    assert response.status_code == 200
    assert response.json()["data"]["roles"] == ["admin"]
    assert login.status_code == 200


@pytest.mark.parametrize(
    "body", [{}, {"roles": None}, {"is_active": None}, {"email": None}, {"roles": ["x"]}]
)
async def test_update_validation(
    app: FastAPI, admin_headers: dict[str, str], body: dict[str, Any]
) -> None:
    async with async_test_client(app, headers=admin_headers) as client:
        user = await _create(client)
        response = await client.patch(f"{URL}/{user['id']}", json=body)
    assert response.status_code == 422


async def test_delete(app: FastAPI, admin_headers: dict[str, str]) -> None:
    async with async_test_client(app, headers=admin_headers) as client:
        user = await _create(client)
        deleted = await client.delete(f"{URL}/{user['id']}")
        after = await client.get(f"{URL}/{user['id']}")
    assert deleted.status_code == 204
    assert after.status_code == 404
    assert after.json()["error_code"] == USER_NOT_FOUND_CODE


@pytest.mark.parametrize("method", ["GET", "PATCH", "DELETE"])
async def test_unknown_id(app: FastAPI, admin_headers: dict[str, str], method: str) -> None:
    async with async_test_client(app, headers=admin_headers) as client:
        response = await client.request(method, f"{URL}/{uuid4()}", json={"full_name": "x"})
    assert response.status_code == 404


async def test_admin_cannot_lock_themselves_out(
    app: FastAPI, token_headers: Callable[..., dict[str, str]]
) -> None:
    admin_id = str(uuid4())
    async with async_test_client(app, headers=token_headers("admin", subject=admin_id)) as client:
        demote = await client.patch(f"{URL}/{admin_id}", json={"roles": ["viewer"]})
        disable = await client.patch(f"{URL}/{admin_id}", json={"is_active": False})
        delete = await client.delete(f"{URL}/{admin_id}")
    for response in (demote, disable, delete):
        assert response.status_code == 409
        assert response.json()["error_code"] == USER_SELF_LOCKOUT_CODE


@pytest.mark.parametrize(
    ("method", "path"),
    [("GET", URL), ("POST", URL), ("GET", f"{URL}/{uuid4()}"), ("DELETE", f"{URL}/{uuid4()}")],
)
async def test_non_admins_are_forbidden(
    app: FastAPI, editor_headers: dict[str, str], method: str, path: str
) -> None:
    async with async_test_client(app) as client:
        anonymous = await client.request(method, path, json={})
        editor = await client.request(method, path, json={}, headers=editor_headers)
    assert anonymous.status_code == 401
    assert editor.status_code == 403
