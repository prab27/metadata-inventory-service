"""
Unit tests for the metadata service (business logic layer).

All database and HTTP calls are mocked so these tests are fully isolated.
"""

import pytest
from unittest.mock import AsyncMock, patch

import httpx

from app.services import metadata_service
from tests.conftest import SAMPLE_RECORD, TEST_URL, make_record


class TestCreateOrUpdateMetadata:
    @pytest.mark.asyncio
    async def test_fetches_and_stores(self):
        record = make_record()
        with (
            patch(
                "app.services.metadata_service.fetch_metadata",
                new_callable=AsyncMock,
                return_value=record,
            ),
            patch(
                "app.services.metadata_service.metadata_repo.upsert_record",
                new_callable=AsyncMock,
                return_value=record,
            ) as mock_upsert,
        ):
            result = await metadata_service.create_or_update_metadata(TEST_URL)

        assert result.url == TEST_URL
        mock_upsert.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_timeout_propagates(self):
        with patch(
            "app.services.metadata_service.fetch_metadata",
            new_callable=AsyncMock,
            side_effect=httpx.TimeoutException("timeout"),
        ):
            with pytest.raises(httpx.TimeoutException):
                await metadata_service.create_or_update_metadata(TEST_URL)

    @pytest.mark.asyncio
    async def test_request_error_propagates(self):
        with patch(
            "app.services.metadata_service.fetch_metadata",
            new_callable=AsyncMock,
            side_effect=httpx.ConnectError("refused"),
        ):
            with pytest.raises(httpx.RequestError):
                await metadata_service.create_or_update_metadata(TEST_URL)


class TestGetMetadata:
    @pytest.mark.asyncio
    async def test_returns_record_when_found(self):
        with patch(
            "app.services.metadata_service.metadata_repo.find_by_url",
            new_callable=AsyncMock,
            return_value=SAMPLE_RECORD,
        ):
            result = await metadata_service.get_metadata(TEST_URL)

        assert result is not None
        assert result.url == TEST_URL

    @pytest.mark.asyncio
    async def test_returns_none_when_not_found(self):
        with patch(
            "app.services.metadata_service.metadata_repo.find_by_url",
            new_callable=AsyncMock,
            return_value=None,
        ):
            result = await metadata_service.get_metadata(TEST_URL)

        assert result is None


class TestBackgroundFetchAndStore:
    @pytest.mark.asyncio
    async def test_success_path(self):
        record = make_record()
        with (
            patch(
                "app.services.metadata_service.fetch_metadata",
                new_callable=AsyncMock,
                return_value=record,
            ),
            patch(
                "app.services.metadata_service.metadata_repo.upsert_record",
                new_callable=AsyncMock,
                return_value=record,
            ) as mock_upsert,
        ):
            # Should complete without raising
            await metadata_service.background_fetch_and_store(TEST_URL)

        mock_upsert.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_timeout_is_swallowed(self):
        """Background tasks must not crash on transient fetch errors."""
        with patch(
            "app.services.metadata_service.fetch_metadata",
            new_callable=AsyncMock,
            side_effect=httpx.TimeoutException("timeout"),
        ):
            # Should NOT raise — errors are logged and swallowed
            await metadata_service.background_fetch_and_store(TEST_URL)

    @pytest.mark.asyncio
    async def test_request_error_is_swallowed(self):
        with patch(
            "app.services.metadata_service.fetch_metadata",
            new_callable=AsyncMock,
            side_effect=httpx.ConnectError("refused"),
        ):
            await metadata_service.background_fetch_and_store(TEST_URL)

    @pytest.mark.asyncio
    async def test_unexpected_error_is_swallowed(self):
        with patch(
            "app.services.metadata_service.fetch_metadata",
            new_callable=AsyncMock,
            side_effect=RuntimeError("something broke"),
        ):
            await metadata_service.background_fetch_and_store(TEST_URL)
