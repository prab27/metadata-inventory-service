# HTTP Metadata Inventory Service

A FastAPI microservice that collects and stores HTTP headers, cookies, and
page source for arbitrary URLs, with asynchronous background fetching on
cache misses.

## Tech Stack

| Component     | Technology       |
|---------------|-----------------|
| Language      | Python 3.11+    |
| Web Framework | FastAPI         |
| Database      | MongoDB (Motor) |
| Orchestration | Docker Compose  |
| Testing       | Pytest          |

---

## Quick Start (Docker Compose)

```bash
# Clone the repository
git clone <repo-url>
cd metadata-inventory-service

# Start API + MongoDB (detached)
docker-compose up --build -d

# Tail logs
docker-compose logs -f api
```

The API will be available at **http://localhost:8000**.

Interactive docs: **http://localhost:8000/docs**

---

## API Reference

### `POST /metadata`

Synchronously fetch and store metadata for a URL.

**Request body**
```json
{ "url": "https://example.com" }
```

**Responses**
| Status | Meaning                        |
|--------|-------------------------------|
| 201    | Created — full record returned |
| 400    | Invalid / unreachable URL      |
| 422    | Validation error               |
| 504    | Target URL timed out           |

**Example**
```bash
curl -X POST http://localhost:8000/metadata \
  -H "Content-Type: application/json" \
  -d '{"url": "https://example.com"}'
```

---

### `GET /metadata?url=<url>`

Retrieve stored metadata. Returns cached data immediately; schedules a
background fetch on a cache miss.

**Query parameters**
| Parameter | Type   | Required | Description            |
|-----------|--------|----------|------------------------|
| `url`     | string | Yes      | URL to look up         |

**Responses**
| Status | Meaning                                        |
|--------|------------------------------------------------|
| 200    | Found — full metadata record returned          |
| 202    | Not found — background fetch scheduled         |
| 422    | Missing `url` query parameter                  |

**Example — cache hit**
```bash
curl "http://localhost:8000/metadata?url=https://example.com"
```

**Example — cache miss (202)**
```bash
curl "http://localhost:8000/metadata?url=https://new-url.example.com"
# Returns 202; retry after a few seconds to get the collected data
```

---

## Background Worker Architecture

On a GET cache miss the service:

1. **Immediately** responds with `202 Accepted`.
2. Schedules a coroutine via FastAPI's built-in `BackgroundTasks` mechanism.
3. The coroutine runs **after** the response is sent — no blocking, no
   self-HTTP loops.
4. Once complete the record is persisted in MongoDB and available on the
   next GET.

---

## Running Tests (local)

```bash
# Install dependencies
pip install -r requirements.txt

# Run all tests
pytest

# Run with verbose output
pytest -v

# Run a specific test file
pytest tests/test_api_endpoints.py -v
```

All tests are fully isolated — no live database or network access required.

---

## Project Structure

```
.
├── app/
│   ├── main.py                 # FastAPI app + lifespan hooks
│   ├── config.py               # Pydantic settings (env vars)
│   ├── database.py             # Motor client, connection management
│   ├── models/
│   │   └── metadata.py         # Pydantic request/response models
│   ├── repositories/
│   │   └── metadata_repo.py    # MongoDB CRUD operations
│   ├── services/
│   │   ├── fetcher.py          # httpx-based URL fetcher
│   │   └── metadata_service.py # Business logic orchestration
│   └── routers/
│       └── metadata.py         # POST /metadata, GET /metadata
├── tests/
│   ├── conftest.py             # Shared fixtures & test data
│   ├── test_models.py          # Pydantic model tests
│   ├── test_fetcher.py         # Fetcher service tests
│   ├── test_metadata_service.py# Service layer tests
│   ├── test_repository.py      # Repository layer tests
│   └── test_api_endpoints.py   # End-to-end API tests
├── Dockerfile                  # Multi-stage build
├── docker-compose.yml          # API + MongoDB orchestration
├── requirements.txt
├── pytest.ini
└── .env.example
```

---

## Environment Variables

Copy `.env.example` to `.env` and adjust as needed.

| Variable                | Default                | Description                        |
|-------------------------|------------------------|------------------------------------|
| `MONGO_URI`             | `mongodb://mongo:27017`| MongoDB connection string          |
| `MONGO_DB_NAME`         | `metadata_inventory`   | Database name                      |
| `MONGO_COLLECTION_NAME` | `metadata`             | Collection name                    |
| `FETCH_TIMEOUT_SECONDS` | `15.0`                 | HTTP request timeout               |
| `FETCH_MAX_REDIRECTS`   | `5`                    | Maximum redirects to follow        |
| `LOG_LEVEL`             | `INFO`                 | Application log level              |

---

## Database Schema

Each document in the `metadata` collection:

```json
{
  "url":         "https://example.com",
  "status_code": 200,
  "headers":     { "content-type": "text/html", ... },
  "cookies":     { "session": "abc123" },
  "page_source": "<html>...</html>",
  "fetched_at":  "2024-01-01T00:00:00Z",
  "created_at":  "2024-01-01T00:00:00Z"
}
```

A **unique index** on `url` ensures fast O(log n) lookups and prevents
duplicate records on concurrent upserts.
