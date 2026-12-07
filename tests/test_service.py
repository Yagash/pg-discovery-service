from pathlib import Path

import pytest
from python_backend_server.core import assert_feature_docs_match
from python_backend_server.testing import async_test_client

from app.create_server import SERVICE_NAME, create_server

ENDPOINTS_DIR = Path(__file__).resolve().parents[1] / "src" / "endpoints"

pytestmark = pytest.mark.anyio


async def test_health_endpoints() -> None:
    async with async_test_client(create_server()) as client:
        health = await client.get("/health")
        ready = await client.get("/health/ready")
    assert health.json() == {"status": "ok", "service": SERVICE_NAME}
    assert ready.status_code == 200
    assert "database" in ready.text


def test_every_endpoint_is_documented_and_docs_match_openapi() -> None:
    assert_feature_docs_match(
        create_server(),
        ENDPOINTS_DIR,
        require_documented_prefix="/api/v1",
    )
