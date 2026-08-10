# api-client

A small, resilient **async REST API client** for Python, built on [`httpx`](https://www.python-httpx.org/) and [`tenacity`](https://tenacity.readthedocs.io/).

It handles retries with exponential backoff + jitter, distinguishes retryable (5xx, 429, network) errors from non-retryable (4xx) ones, and reuses a single connection pool via `httpx.AsyncClient`.

## Features

- ⚡ **Async I/O** — run multiple requests concurrently with `asyncio.gather`
- 🔁 **Automatic retries** — exponential backoff with jitter via `tenacity`
- 🎯 **Smart error handling** — retries transient failures (5xx, 429, network errors), fails fast on client errors (4xx)
- 🔐 **Env-based config** — no secrets hardcoded in source
- 🧩 **Simple interface** — `get`, `list`, `create`, `update`, `delete` convenience methods, plus a raw `send_request` for anything else

## Installation

```bash
git clone https://github.com/your-username/api-client.git
cd api-client
pip install -r requirements.txt
```

Or install as an editable package:

```bash
pip install -e .
```

## Configuration

Copy `.env.example` to `.env` and fill in your values, or export them directly:

```bash
cp .env.example .env
```

| Variable          | Description                        | Default                        |
|-------------------|-------------------------------------|---------------------------------|
| `API_BASE_URL`    | Base URL of the target API          | `https://api.example.com/v1`   |
| `API_KEY`         | Bearer token for authentication     | *(required)*                   |
| `API_TIMEOUT`     | Per-request timeout in seconds      | `10`                            |
| `API_MAX_RETRIES` | Max retry attempts per request      | `3`                             |

## Usage

```python
import asyncio
from api_client import AsyncAPIClient

async def main():
    async with AsyncAPIClient() as client:
        resources = await client.list_resources()
        new_resource = await client.create_resource({"name": "Test Item", "value": 100})
        print(new_resource)

asyncio.run(main())
```

Or pass config explicitly instead of using environment variables:

```python
client = AsyncAPIClient(
    base_url="https://api.example.com/v1",
    api_key="your_api_key_here",
)
```

### Concurrent requests

```python
async with AsyncAPIClient() as client:
    resource_a, resource_b = await asyncio.gather(
        client.get_resource("id_1"),
        client.get_resource("id_2"),
    )
```

### Error handling

```python
from api_client import APIError, RetryableAPIError

try:
    await client.get_resource("missing_id")
except APIError as e:
    # Non-retryable, e.g. 404, 400
    print(e.status_code, e)
except RetryableAPIError as e:
    # All retries exhausted on a transient failure
    print(e)
```

See [`examples/example_usage.py`](examples/example_usage.py) for a full runnable example.

## Project structure

```
api-client/
├── api_client/
│   ├── __init__.py      # Public exports
│   └── client.py         # AsyncAPIClient + exceptions
├── examples/
│   └── example_usage.py
├── .env.example
├── .gitignore
├── pyproject.toml
├── requirements.txt
└── README.md
```

