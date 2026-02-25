"""
Pydantic models for metadata request/response validation and serialization.
"""

from datetime import datetime, timezone
from typing import Any

from pydantic import AnyHttpUrl, BaseModel, Field


class URLRequest(BaseModel):
    """Request body for submitting a URL for metadata collection."""

    url: AnyHttpUrl = Field(..., description="The URL to collect metadata for.")


class MetadataRecord(BaseModel):
    """Full metadata record stored in and returned from MongoDB."""

    url: str = Field(..., description="The normalized URL string.")
    status_code: int = Field(..., description="HTTP response status code.")
    headers: dict[str, str] = Field(
        default_factory=dict, description="HTTP response headers."
    )
    cookies: dict[str, str] = Field(
        default_factory=dict, description="Cookies returned with the response."
    )
    page_source: str = Field(default="", description="Raw HTML page source.")
    fetched_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Timestamp of last fetch.",
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Timestamp of first creation.",
    )


class MetadataResponse(BaseModel):
    """API response schema for a successfully retrieved metadata record."""

    url: str
    status_code: int
    headers: dict[str, str]
    cookies: dict[str, str]
    page_source: str
    fetched_at: datetime
    created_at: datetime


class AcknowledgementResponse(BaseModel):
    """API response schema returned when background fetch is triggered."""

    status: str = "accepted"
    message: str
    url: str


class ErrorResponse(BaseModel):
    """Generic error response schema."""

    detail: str
