"""
Shared pytest fixtures for unit and integration tests.

Strategy:
  - All MongoDB calls are patched at the repository layer so tests run without
    a live database.
  - All outbound HTTP calls are patched via httpx's MockTransport / respx so
    tests run without network access.
  - The FastAPI TestClient (sync) is used for endpoint integration tests.
"""

from datetime import datetime, timezone
from unittest.mock import AsyncMock, patch

import httpx
import pytest
from fastapi.testclient import TestClient

from app.models.metadata import MetadataRecord

# ---------------------------------------------------------------------------
# Shared test data
# ---------------------------------------------------------------------------

TEST_URL = "https://example.com"

SAMPLE_RECORD = MetadataRecord(
    url=TEST_URL,
    status_code=200,
    headers={"content-type": "text/html", "server": "ECS"},
    cookies={"session": "abc123"},
    page_source="<html><body>Hello</body></html>",
    fetched_at=datetime(2024, 1, 1, tzinfo=timezone.utc),
    created_at=datetime(2024, 1, 1, tzinfo=timezone.utc),
)


# ---------------------------------------------------------------------------
# App fixture — patches DB connection so tests don't need a real MongoDB
# ---------------------------------------------------------------------------

@pytest.fixture()
def app_client():
    """
    Create a TestClient with the DB connect/disconnect lifecycle bypassed.

    This lets us test the full API layer without a running MongoDB instance.
    """
    with (
        patch("app.database.connect", new_callable=AsyncMock),
        patch("app.database.disconnect", new_callable=AsyncMock),
    ):
        from app.main import app
        with TestClient(app, raise_server_exceptions=True) as client:
            yield client


# ---------------------------------------------------------------------------
# Helper: build a fake MetadataRecord similar to what the fetcher would return
# ---------------------------------------------------------------------------

def make_record(**kwargs) -> MetadataRecord:
    defaults = dict(
        url=TEST_URL,
        status_code=200,
        headers={"content-type": "text/html"},
        cookies={},
        page_source="<html/>",
        fetched_at=datetime(2024, 6, 1, tzinfo=timezone.utc),
        created_at=datetime(2024, 6, 1, tzinfo=timezone.utc),
    )
    defaults.update(kwargs)
    return MetadataRecord(**defaults)
