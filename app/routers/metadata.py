"""
FastAPI router for the metadata inventory endpoints.

Routes:
  POST /metadata  — synchronously fetch & store metadata for a URL.
  GET  /metadata  — retrieve stored metadata; triggers background fetch on miss.
"""

import logging

import httpx
from fastapi import APIRouter, BackgroundTasks, HTTPException, Query, status

from app.models.metadata import (
    AcknowledgementResponse,
    MetadataResponse,
    URLRequest,
)
from app.services import metadata_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/metadata", tags=["Metadata"])


@router.post(
    "",
    response_model=MetadataResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create or refresh a metadata record for a URL",
    responses={
        201: {"description": "Metadata successfully collected and stored."},
        400: {"description": "Invalid or unreachable URL."},
        504: {"description": "Request to target URL timed out."},
    },
)
async def create_metadata(payload: URLRequest) -> MetadataResponse:
    """
    **POST /metadata**

    Accepts a URL, immediately fetches its HTTP headers, cookies, and page
    source, then persists the result in MongoDB.

    - If the URL was previously recorded it will be refreshed (upsert).
    - Returns the full metadata record on success.
    """
    url = str(payload.url)
    try:
        record = await metadata_service.create_or_update_metadata(url)
    except httpx.TimeoutException:
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail=f"Request to {url!r} timed out.",
        )
    except httpx.RequestError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to reach {url!r}: {exc}",
        )
    return MetadataResponse(**record.model_dump())


@router.get(
    "",
    summary="Retrieve metadata for a URL",
    responses={
        200: {"description": "Metadata record found and returned.", "model": MetadataResponse},
        202: {"description": "Record not found; background fetch scheduled.", "model": AcknowledgementResponse},
    },
)
async def get_metadata(
    background_tasks: BackgroundTasks,
    url: str = Query(..., description="The URL whose metadata you want to retrieve."),
) -> MetadataResponse | AcknowledgementResponse:
    """
    **GET /metadata?url=<url>**

    **Cache hit (200):** Returns the stored metadata record immediately.

    **Cache miss (202):** Schedules a background fetch and returns an
    acknowledgement. The record will be available on the next GET request
    once the background task completes.

    The background fetch runs *after* the response is sent, so the API
    remains fully responsive and no self-HTTP calls are made.
    """
    record = await metadata_service.get_metadata(url)

    if record is not None:
        return MetadataResponse(**record.model_dump())

    # Cache miss — schedule non-blocking background collection
    background_tasks.add_task(metadata_service.background_fetch_and_store, url)
    logger.info("Cache miss for %s — background fetch scheduled.", url)

    from fastapi.responses import JSONResponse

    return JSONResponse(
        status_code=status.HTTP_202_ACCEPTED,
        content={
            "status": "accepted",
            "message": (
                "Metadata for this URL is not yet available. "
                "A background collection job has been scheduled. "
                "Please retry your request shortly."
            ),
            "url": url,
        },
    )
