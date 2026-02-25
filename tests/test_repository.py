"""
Unit tests for the metadata repository layer.

All MongoDB calls are mocked at the Motor collection level, so no real
database connection is required.
"""

from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.models.metadata import MetadataRecord
from app.repositories import metadata_repo
from tests.conftest import SAMPLE_RECORD, TEST_URL, make_record


def _doc_from_record(record: MetadataRecord) -> dict:
    """Convert a MetadataRecord to the dict form that MongoDB returns."""
    return {**record.model_dump(), "_id": "mock_object_id"}


class TestFindByUrl:
    @pytest.mark.asyncio
    async def test_returns_record_when_found(self):
        doc = _doc_from_record(SAMPLE_RECORD)
        mock_collection = AsyncMock()
        mock_collection.find_one = AsyncMock(return_value=doc)

        with patch("app.repositories.metadata_repo.get_collection", return_value=mock_collection):
            result = await metadata_repo.find_by_url(TEST_URL)

        assert result is not None
        assert result.url == TEST_URL
        assert result.status_code == 200

    @pytest.mark.asyncio
    async def test_returns_none_when_not_found(self):
        mock_collection = AsyncMock()
        mock_collection.find_one = AsyncMock(return_value=None)

        with patch("app.repositories.metadata_repo.get_collection", return_value=mock_collection):
            result = await metadata_repo.find_by_url(TEST_URL)

        assert result is None

    @pytest.mark.asyncio
    async def test_object_id_stripped(self):
        """The _id field from MongoDB must not appear in the returned record."""
        doc = _doc_from_record(SAMPLE_RECORD)
        mock_collection = AsyncMock()
        mock_collection.find_one = AsyncMock(return_value=doc)

        with patch("app.repositories.metadata_repo.get_collection", return_value=mock_collection):
            result = await metadata_repo.find_by_url(TEST_URL)

        assert not hasattr(result, "_id")


class TestUpsertRecord:
    @pytest.mark.asyncio
    async def test_upserts_and_returns_record(self):
        record = make_record()
        doc = _doc_from_record(record)
        mock_collection = AsyncMock()
        mock_collection.find_one_and_replace = AsyncMock(return_value=doc)

        with patch("app.repositories.metadata_repo.get_collection", return_value=mock_collection):
            result = await metadata_repo.upsert_record(record)

        assert result.url == TEST_URL
        mock_collection.find_one_and_replace.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_upsert_uses_correct_filter(self):
        record = make_record()
        doc = _doc_from_record(record)
        mock_collection = AsyncMock()
        mock_collection.find_one_and_replace = AsyncMock(return_value=doc)

        with patch("app.repositories.metadata_repo.get_collection", return_value=mock_collection):
            await metadata_repo.upsert_record(record)

        call_args = mock_collection.find_one_and_replace.call_args
        # First positional arg is the filter dict
        assert call_args[0][0] == {"url": TEST_URL}


class TestRecordExists:
    @pytest.mark.asyncio
    async def test_returns_true_when_exists(self):
        mock_collection = AsyncMock()
        mock_collection.count_documents = AsyncMock(return_value=1)

        with patch("app.repositories.metadata_repo.get_collection", return_value=mock_collection):
            result = await metadata_repo.record_exists(TEST_URL)

        assert result is True

    @pytest.mark.asyncio
    async def test_returns_false_when_not_exists(self):
        mock_collection = AsyncMock()
        mock_collection.count_documents = AsyncMock(return_value=0)

        with patch("app.repositories.metadata_repo.get_collection", return_value=mock_collection):
            result = await metadata_repo.record_exists(TEST_URL)

        assert result is False
