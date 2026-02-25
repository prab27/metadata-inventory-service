"""
MongoDB connection management using Motor (async driver).

Provides a single shared client and database reference throughout the app
lifecycle, with startup/shutdown hooks for connection management.
"""

import logging

from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorCollection
from pymongo import ASCENDING, IndexModel

from app.config import get_settings

logger = logging.getLogger(__name__)

# Module-level client — initialized on app startup
_client: AsyncIOMotorClient | None = None


def get_client() -> AsyncIOMotorClient:
    """Return the active Motor client. Raises if not yet initialized."""
    if _client is None:
        raise RuntimeError("Database client is not initialized. Call connect() first.")
    return _client


def get_collection() -> AsyncIOMotorCollection:
    """Return the metadata MongoDB collection."""
    settings = get_settings()
    db = get_client()[settings.mongo_db_name]
    return db[settings.mongo_collection_name]


async def connect() -> None:
    """Create the MongoDB client and ensure required indexes exist."""
    global _client
    settings = get_settings()
    logger.info("Connecting to MongoDB at %s", settings.mongo_uri)
    _client = AsyncIOMotorClient(
        settings.mongo_uri,
        serverSelectionTimeoutMS=5000,
    )
    # Verify connectivity eagerly
    await _client.admin.command("ping")
    logger.info("MongoDB connection established.")

    # Ensure a unique index on the 'url' field for fast O(log n) lookups
    collection = get_collection()
    index = IndexModel([("url", ASCENDING)], unique=True, name="url_unique_idx")
    await collection.create_indexes([index])
    logger.info("MongoDB indexes ensured.")


async def disconnect() -> None:
    """Close the MongoDB client gracefully."""
    global _client
    if _client is not None:
        _client.close()
        _client = None
        logger.info("MongoDB connection closed.")
