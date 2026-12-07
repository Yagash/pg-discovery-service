from typing import Any
from uuid import uuid4

import httpx
import pytest
from fastapi import FastAPI
from pytest_mock import MockerFixture
from python_backend_server.core import report_error
from python_backend_server.testing import async_test_client, override_dependency

from app.create_server import create_server
from services.note_service import (
    get_note_service,
)

from . import note_handler as handler_module
from .note_const import (
    NOTE_NOT_FOUND_CODE,
    NOTE_REQUEST_FAILED,
    NOTE_REQUEST_FAILED_CODE,
    NOTE_TITLE_MAX_LENGTH,
)

URL = "/api/v1/notes"

pytestmark = pytest.mark.anyio


@pytest.fixture
def app() -> FastAPI:
    return create_server()


async def _create(client: httpx.AsyncClient, **body: Any) -> dict[str, Any]:
    response = await client.post(URL, json={"title": "First", **body})
    assert response.status_code == 201, response.text
    data: dict[str, Any] = response.json()["data"]
    return data


async def test_create(
    app: FastAPI,
    editor_headers: dict[str, str],
) -> None:
    async with async_test_client(app, headers=editor_headers) as client:
        response = await client.post(URL, json={"title": "  First  ", "description": "Details"})
    assert response.status_code == 201
    body = response.json()
    assert body["success"] is True
    assert body["data"]["title"] == "First"
    assert body["data"]["description"] == "Details"


async def test_get(
    app: FastAPI,
    editor_headers: dict[str, str],
) -> None:
    async with async_test_client(app, headers=editor_headers) as client:
        created = await _create(client)
        response = await client.get(f"{URL}/{created['id']}")
    assert response.status_code == 200
    assert response.json()["data"] == created


async def test_list_paginates_oldest_first(
    app: FastAPI,
    editor_headers: dict[str, str],
) -> None:
    async with async_test_client(app, headers=editor_headers) as client:
        for title in ("a", "b", "c"):
            await _create(client, title=title)
        response = await client.get(URL, params={"limit": 2, "offset": 1})
    page = response.json()["data"]
    assert [item["title"] for item in page["items"]] == ["b", "c"]
    assert (page["total"], page["limit"], page["offset"]) == (3, 2, 1)


async def test_update_changes_only_submitted_fields(
    app: FastAPI,
    editor_headers: dict[str, str],
) -> None:
    async with async_test_client(app, headers=editor_headers) as client:
        created = await _create(client, description="keep")
        response = await client.patch(f"{URL}/{created['id']}", json={"title": "Renamed"})
    data = response.json()["data"]
    assert response.status_code == 200
    assert (data["title"], data["description"]) == ("Renamed", "keep")
    assert data["updated_at"] >= created["updated_at"]


async def test_delete(
    app: FastAPI,
    editor_headers: dict[str, str],
) -> None:
    async with async_test_client(app, headers=editor_headers) as client:
        created = await _create(client)
        deleted = await client.delete(f"{URL}/{created['id']}")
        after = await client.get(f"{URL}/{created['id']}")
    assert deleted.status_code == 204
    assert deleted.content == b""
    assert after.status_code == 404


@pytest.mark.parametrize("method", ["GET", "PATCH", "DELETE"])
async def test_unknown_id_is_not_found(
    app: FastAPI, editor_headers: dict[str, str], method: str
) -> None:
    async with async_test_client(app, headers=editor_headers) as client:
        response = await client.request(method, f"{URL}/{uuid4()}", json={"title": "x"})
    assert response.status_code == 404
    assert response.json()["error_code"] == NOTE_NOT_FOUND_CODE


async def test_malformed_id_is_rejected(
    app: FastAPI,
    editor_headers: dict[str, str],
) -> None:
    async with async_test_client(app, headers=editor_headers) as client:
        response = await client.get(f"{URL}/not-a-uuid")
    assert response.status_code == 422


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"title": ""},
        {"title": "   "},
        {"title": "x" * (NOTE_TITLE_MAX_LENGTH + 1)},
        {"title": "ok", "unknown": 1},
    ],
)
async def test_create_validation(
    app: FastAPI, editor_headers: dict[str, str], body: dict[str, Any]
) -> None:
    async with async_test_client(app, headers=editor_headers) as client:
        response = await client.post(URL, json=body)
    assert response.status_code == 422
    assert response.json()["error_code"] == "VALIDATION_ERROR"


@pytest.mark.parametrize("body", [{}, {"title": None}, {"title": ""}])
async def test_update_validation(
    app: FastAPI, editor_headers: dict[str, str], body: dict[str, Any]
) -> None:
    async with async_test_client(app, headers=editor_headers) as client:
        created = await _create(client)
        response = await client.patch(f"{URL}/{created['id']}", json=body)
    assert response.status_code == 422


@pytest.mark.parametrize("params", [{"limit": 0}, {"limit": 101}, {"offset": -1}])
async def test_list_validation(
    app: FastAPI, editor_headers: dict[str, str], params: dict[str, int]
) -> None:
    async with async_test_client(app, headers=editor_headers) as client:
        response = await client.get(URL, params=params)
    assert response.status_code == 422


async def test_unexpected_error_is_hidden_and_reported(
    app: FastAPI,
    editor_headers: dict[str, str],
    mocker: MockerFixture,
) -> None:
    class FailingService:
        async def create(self, title: str, description: str | None) -> None:
            raise RuntimeError("internal detail")

    reported = mocker.patch.object(handler_module, "report_error", wraps=report_error)
    with override_dependency(app, get_note_service, FailingService):
        async with async_test_client(app, headers=editor_headers) as client:
            response = await client.post(URL, json={"title": "First"})

    assert response.status_code == 500
    body = response.json()
    assert body["message"] == NOTE_REQUEST_FAILED
    assert body["error_code"] == NOTE_REQUEST_FAILED_CODE
    assert "internal detail" not in response.text
    reported.assert_called_once()


async def test_requires_a_token(app: FastAPI) -> None:
    async with async_test_client(app) as client:
        response = await client.get(URL)
    assert response.status_code == 401


async def test_viewer_can_read_but_not_manage(
    app: FastAPI,
    viewer_headers: dict[str, str],
) -> None:
    async with async_test_client(app, headers=viewer_headers) as client:
        listed = await client.get(URL)
        created = await client.post(URL, json={"title": "First"})
    assert listed.status_code == 200
    assert created.status_code == 403
