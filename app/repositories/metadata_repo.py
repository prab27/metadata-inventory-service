"""
Repository layer: all MongoDB CRUD operations for the metadata collection.

Keeps raw database access isolated from business logic, making the service
layer testable without a live database.
"""

import logging
from datetime import datetime

from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError

from app.database import get_collection
from app.models.metadata import MetadataRecord

logger = logging.getLogger(__name__)


async def find_by_url(url: str) -> MetadataRecord | None:
    """
    Look up a metadata record by its URL.

    Returns the record if found, or None if it does not exist.
    """
    collection = get_collection()
    doc = await collection.find_one({"url": url})
    if doc is None:
        return None
    doc.pop("_id", None)
    return MetadataRecord(**doc)


async def upsert_record(record: MetadataRecord) -> MetadataRecord:
    """
    Insert a new record or replace an existing one (upsert by URL).

    Uses find_one_and_replace with upsert=True so that concurrent background
    tasks targeting the same URL do not produce duplicates.
    """
    collection = get_collection()
    payload = record.model_dump()

    updated = await collection.find_one_and_replace(
        {"url": record.url},
        payload,
        upsert=True,
        return_document=ReturnDocument.AFTER,
    )
    updated.pop("_id", None)
    logger.debug("Upserted metadata record for URL: %s", record.url)
    return MetadataRecord(**updated)


async def record_exists(url: str) -> bool:
    """Return True if a metadata record exists for the given URL."""
    collection = get_collection()
    count = await collection.count_documents({"url": url}, limit=1)
    return count > 0
