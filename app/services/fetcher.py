"""
HTTP Fetcher Service: responsible for collecting headers, cookies, and page
source from a target URL using an async HTTP client.

Design decisions:
- Uses httpx (async) for non-blocking I/O.
- A single shared client is reused across requests for connection pooling.
- JavaScript rendering is explicitly out of scope; only static content is
  retrieved (per the challenge specification).
"""

import logging
from datetime import datetime, timezone

import httpx

from app.config import get_settings
from app.models.metadata import MetadataRecord

logger = logging.getLogger(__name__)

# Browser-like User-Agent to reduce bot-detection rejections
_USER_AGENT = (
    "Mozilla/5.0 (compatible; MetadataInventoryBot/1.0; +https://example.com/bot)"
)


def _build_client() -> httpx.AsyncClient:
    """Construct a configured async HTTP client."""
    settings = get_settings()
    return httpx.AsyncClient(
        timeout=httpx.Timeout(settings.fetch_timeout_seconds),
        max_redirects=settings.fetch_max_redirects,
        headers={"User-Agent": _USER_AGENT},
        follow_redirects=True,
    )


async def fetch_metadata(url: str) -> MetadataRecord:
    """
    Perform an HTTP GET request for *url* and return a MetadataRecord.

    Raises:
        httpx.TimeoutException: if the request exceeds the configured timeout.
        httpx.RequestError: for connectivity / DNS failures.
        ValueError: if the provided URL is invalid.
    """
    logger.info("Fetching metadata for URL: %s", url)
    now = datetime.now(tz=timezone.utc)

    async with _build_client() as client:
        response = await client.get(url)

    # Convert header/cookie objects to plain dicts (JSON-serialisable)
    headers: dict[str, str] = dict(response.headers)
    cookies: dict[str, str] = {k: v for k, v in response.cookies.items()}
    page_source: str = response.text

    logger.info(
        "Fetched %s — status=%d, headers=%d, content_len=%d",
        url,
        response.status_code,
        len(headers),
        len(page_source),
    )

    return MetadataRecord(
        url=url,
        status_code=response.status_code,
        headers=headers,
        cookies=cookies,
        page_source=page_source,
        fetched_at=now,
        created_at=now,
    )
