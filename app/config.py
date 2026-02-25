"""
Application configuration via environment variables using Pydantic Settings.
"""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """All application settings loaded from environment variables or .env file."""

    # MongoDB connection
    mongo_uri: str = "mongodb://localhost:27017"
    mongo_db_name: str = "metadata_inventory"
    mongo_collection_name: str = "metadata"

    # HTTP fetcher settings
    fetch_timeout_seconds: float = 15.0
    fetch_max_redirects: int = 5

    # Application settings
    app_title: str = "HTTP Metadata Inventory Service"
    app_version: str = "1.0.0"
    app_description: str = (
        "Collects and stores HTTP headers, cookies, and page source for given URLs."
    )
    log_level: str = "INFO"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance (singleton pattern)."""
    return Settings()
