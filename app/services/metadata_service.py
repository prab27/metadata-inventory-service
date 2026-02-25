"""
Metadata Service: orchestrates the business logic between the HTTP fetcher
and the repository layer.

This module is the single source of truth for:
  - Creating/updating a metadata record synchronously (POST flow).
  - Retrieving a cached record (GET hit).
  - Triggering a background fetch when no record exists (GET miss).
"""

import asyncio
import logging

import httpx

from app.models.metadata import MetadataRecord
from app.repositories import metadata_repo
from app.services.fetcher import fetch_metadata

logger = logging.getLogger(__name__)


async def create_or_update_metadata(url: str) -> MetadataRecord:
    """
    Fetch live metadata for *url* and persist it in the database.

    This is the synchronous (blocking) path used by the POST endpoint.
    The caller waits for the full fetch + save cycle to complete.

    Raises:
        httpx.TimeoutException: propagated from the fetcher on timeout.
        httpx.RequestError: propagated from the fetcher on network errors.
    """
    record = await fetch_metadata(url)
    saved = await metadata_repo.upsert_record(record)
    logger.info("Metadata created/updated for: %s", url)
    return saved


async def get_metadata(url: str) -> MetadataRecord | None:
    """
    Return the cached metadata record for *url*, or None on a cache miss.

    Does NOT trigger background collection; callers should check the return
    value and decide whether to enqueue background work.
    """
    return await metadata_repo.find_by_url(url)


async def background_fetch_and_store(url: str) -> None:
    """
    Background task: fetch live metadata for *url* and persist it.

    This coroutine is scheduled via FastAPI's BackgroundTasks and runs
    after the HTTP response has already been sent to the client.

    Errors are caught and logged rather than re-raised so that a single
    failing URL does not crash the background worker loop.
    """
    logger.info("Background fetch started for: %s", url)
    try:
        record = await fetch_metadata(url)
        await metadata_repo.upsert_record(record)
        logger.info("Background fetch complete for: %s", url)
    except httpx.TimeoutException:
        logger.warning("Background fetch timed out for: %s", url)
    except httpx.RequestError as exc:
        logger.warning("Background fetch failed for %s: %s", url, exc)
    except Exception as exc:  # noqa: BLE001
        logger.error("Unexpected error in background fetch for %s: %s", url, exc)
