"""
Integration tests for the FastAPI endpoints.

Uses FastAPI's TestClient (sync) and mocks the service layer so no real
database or network calls are made.
"""

from unittest.mock import AsyncMock, patch

import httpx
import pytest

from tests.conftest import SAMPLE_RECORD, TEST_URL, make_record


class TestHealthCheck:
    def test_root_returns_ok(self, app_client):
        response = app_client.get("/")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"


class TestPostMetadata:
    def test_success_returns_201(self, app_client):
        """POST with a valid URL that can be fetched returns 201 + full record."""
        record = make_record()
        with patch(
            "app.routers.metadata.metadata_service.create_or_update_metadata",
            new_callable=AsyncMock,
            return_value=record,
        ):
            response = app_client.post("/metadata", json={"url": TEST_URL})

        assert response.status_code == 201
        data = response.json()
        assert data["url"] == TEST_URL
        assert data["status_code"] == 200
        assert "headers" in data
        assert "cookies" in data
        assert "page_source" in data

    def test_invalid_url_returns_422(self, app_client):
        """Pydantic should reject a non-HTTP URL with 422 Unprocessable Entity."""
        response = app_client.post("/metadata", json={"url": "not-a-url"})
        assert response.status_code == 422

    def test_missing_body_returns_422(self, app_client):
        response = app_client.post("/metadata", json={})
        assert response.status_code == 422

    def test_timeout_returns_504(self, app_client):
        """Network timeout should be surfaced as 504 Gateway Timeout."""
        with patch(
            "app.routers.metadata.metadata_service.create_or_update_metadata",
            new_callable=AsyncMock,
            side_effect=httpx.TimeoutException("timeout"),
        ):
            response = app_client.post("/metadata", json={"url": TEST_URL})

        assert response.status_code == 504
        assert "timed out" in response.json()["detail"]

    def test_request_error_returns_400(self, app_client):
        """Connection failures should be surfaced as 400 Bad Request."""
        with patch(
            "app.routers.metadata.metadata_service.create_or_update_metadata",
            new_callable=AsyncMock,
            side_effect=httpx.ConnectError("connection refused"),
        ):
            response = app_client.post("/metadata", json={"url": TEST_URL})

        assert response.status_code == 400
        assert "Failed to reach" in response.json()["detail"]

    def test_response_has_all_required_fields(self, app_client):
        """Verify the response schema matches MetadataResponse."""
        record = make_record(
            headers={"content-type": "text/html"},
            cookies={"session": "xyz"},
            page_source="<html>hi</html>",
            status_code=200,
        )
        with patch(
            "app.routers.metadata.metadata_service.create_or_update_metadata",
            new_callable=AsyncMock,
            return_value=record,
        ):
            response = app_client.post("/metadata", json={"url": TEST_URL})

        data = response.json()
        required_fields = {
            "url", "status_code", "headers", "cookies", "page_source",
            "fetched_at", "created_at",
        }
        assert required_fields.issubset(data.keys())


class TestGetMetadata:
    def test_cache_hit_returns_200(self, app_client):
        """GET for a URL that exists in the DB returns 200 with full record."""
        with patch(
            "app.routers.metadata.metadata_service.get_metadata",
            new_callable=AsyncMock,
            return_value=SAMPLE_RECORD,
        ):
            response = app_client.get("/metadata", params={"url": TEST_URL})

        assert response.status_code == 200
        data = response.json()
        assert data["url"] == TEST_URL
        assert data["status_code"] == 200

    def test_cache_miss_returns_202(self, app_client):
        """GET for an unknown URL returns 202 and schedules background fetch."""
        with (
            patch(
                "app.routers.metadata.metadata_service.get_metadata",
                new_callable=AsyncMock,
                return_value=None,
            ),
            patch(
                "app.routers.metadata.metadata_service.background_fetch_and_store",
                new_callable=AsyncMock,
            ) as mock_bg,
        ):
            response = app_client.get("/metadata", params={"url": TEST_URL})

        assert response.status_code == 202
        data = response.json()
        assert data["status"] == "accepted"
        assert "url" in data
        assert "message" in data

    def test_missing_url_param_returns_422(self, app_client):
        """GET without the url query parameter should return 422."""
        response = app_client.get("/metadata")
        assert response.status_code == 422

    def test_cache_hit_has_correct_fields(self, app_client):
        """Verify all MetadataResponse fields are present on cache hit."""
        with patch(
            "app.routers.metadata.metadata_service.get_metadata",
            new_callable=AsyncMock,
            return_value=SAMPLE_RECORD,
        ):
            response = app_client.get("/metadata", params={"url": TEST_URL})

        data = response.json()
        assert data["cookies"] == {"session": "abc123"}
        assert "<html>" in data["page_source"]
        assert data["headers"]["content-type"] == "text/html"

    def test_202_body_contains_url(self, app_client):
        """The 202 acknowledgement should echo back the requested URL."""
        with patch(
            "app.routers.metadata.metadata_service.get_metadata",
            new_callable=AsyncMock,
            return_value=None,
        ):
            response = app_client.get(
                "/metadata", params={"url": "https://news.ycombinator.com"}
            )

        assert response.status_code == 202
        assert response.json()["url"] == "https://news.ycombinator.com"
