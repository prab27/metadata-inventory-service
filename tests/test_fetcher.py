"""
Unit tests for the HTTP fetcher service.

All outbound HTTP calls are intercepted via httpx's MockTransport so
these tests run entirely offline.
"""

import pytest
import httpx
from unittest.mock import patch, AsyncMock

from app.services.fetcher import fetch_metadata
from app.models.metadata import MetadataRecord


def _make_response(
    status_code: int = 200,
    html: str = "<html><body>Test</body></html>",
    headers: dict | None = None,
    cookies_header: str | None = None,
) -> httpx.Response:
    """Helper to build a fake httpx.Response."""
    default_headers = {"content-type": "text/html; charset=utf-8", "server": "nginx"}
    if headers:
        default_headers.update(headers)
    if cookies_header:
        default_headers["set-cookie"] = cookies_header

    return httpx.Response(
        status_code=status_code,
        headers=default_headers,
        text=html,
        request=httpx.Request("GET", "https://example.com"),
    )


class TestFetchMetadata:
    @pytest.mark.asyncio
    async def test_returns_metadata_record(self):
        mock_response = _make_response(
            status_code=200,
            html="<html>Hello</html>",
        )

        transport = httpx.MockTransport(
            lambda request: mock_response
        )

        with patch("app.services.fetcher._build_client") as mock_build:
            mock_client = AsyncMock()
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock(return_value=False)
            mock_client.get = AsyncMock(return_value=mock_response)
            mock_build.return_value = mock_client

            record = await fetch_metadata("https://example.com")

        assert isinstance(record, MetadataRecord)
        assert record.url == "https://example.com"
        assert record.status_code == 200
        assert "<html>" in record.page_source
        assert "content-type" in record.headers

    @pytest.mark.asyncio
    async def test_headers_captured(self):
        mock_response = _make_response(
            headers={"x-custom-header": "custom-value"}
        )

        with patch("app.services.fetcher._build_client") as mock_build:
            mock_client = AsyncMock()
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock(return_value=False)
            mock_client.get = AsyncMock(return_value=mock_response)
            mock_build.return_value = mock_client

            record = await fetch_metadata("https://example.com")

        assert "x-custom-header" in record.headers

    @pytest.mark.asyncio
    async def test_timeout_propagates(self):
        with patch("app.services.fetcher._build_client") as mock_build:
            mock_client = AsyncMock()
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock(return_value=False)
            mock_client.get = AsyncMock(
                side_effect=httpx.TimeoutException("timed out")
            )
            mock_build.return_value = mock_client

            with pytest.raises(httpx.TimeoutException):
                await fetch_metadata("https://example.com")

    @pytest.mark.asyncio
    async def test_network_error_propagates(self):
        with patch("app.services.fetcher._build_client") as mock_build:
            mock_client = AsyncMock()
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock(return_value=False)
            mock_client.get = AsyncMock(
                side_effect=httpx.ConnectError("connection refused")
            )
            mock_build.return_value = mock_client

            with pytest.raises(httpx.RequestError):
                await fetch_metadata("https://example.com")

    @pytest.mark.asyncio
    async def test_non_200_status_stored(self):
        mock_response = _make_response(status_code=404, html="Not Found")

        with patch("app.services.fetcher._build_client") as mock_build:
            mock_client = AsyncMock()
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock(return_value=False)
            mock_client.get = AsyncMock(return_value=mock_response)
            mock_build.return_value = mock_client

            record = await fetch_metadata("https://example.com")

        assert record.status_code == 404
