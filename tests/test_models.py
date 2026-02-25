"""
Unit tests for Pydantic models (validation, serialization).
"""

import pytest
from pydantic import ValidationError

from app.models.metadata import (
    AcknowledgementResponse,
    MetadataRecord,
    MetadataResponse,
    URLRequest,
)


class TestURLRequest:
    def test_valid_http_url(self):
        req = URLRequest(url="http://example.com")
        assert str(req.url) == "http://example.com/"

    def test_valid_https_url(self):
        req = URLRequest(url="https://example.com/path?q=1")
        assert "example.com" in str(req.url)

    def test_invalid_url_raises(self):
        with pytest.raises(ValidationError):
            URLRequest(url="not-a-url")

    def test_missing_url_raises(self):
        with pytest.raises(ValidationError):
            URLRequest()


class TestMetadataRecord:
    def test_default_timestamps_set(self):
        record = MetadataRecord(
            url="https://example.com",
            status_code=200,
            headers={},
            cookies={},
            page_source="",
        )
        assert record.fetched_at is not None
        assert record.created_at is not None

    def test_all_fields(self):
        record = MetadataRecord(
            url="https://example.com",
            status_code=404,
            headers={"x-foo": "bar"},
            cookies={"c": "v"},
            page_source="<html/>",
        )
        assert record.status_code == 404
        assert record.headers == {"x-foo": "bar"}
        assert record.cookies == {"c": "v"}


class TestAcknowledgementResponse:
    def test_defaults(self):
        resp = AcknowledgementResponse(message="ok", url="https://example.com")
        assert resp.status == "accepted"
