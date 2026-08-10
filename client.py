"""
Async REST API client using httpx + tenacity.

- httpx.AsyncClient enables concurrent requests (asyncio) instead of blocking
  one call at a time like `requests`.
- tenacity handles retry/backoff/jitter declaratively and correctly, instead
  of a hand-rolled sleep loop.
"""

import os
import logging
from typing import Any, Optional

import httpx
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential_jitter,
    retry_if_exception_type,
    before_sleep_log,
    RetryError,
)

logger = logging.getLogger(__name__)

DEFAULT_BASE_URL = os.environ.get("API_BASE_URL", "https://api.example.com/v1")
DEFAULT_TIMEOUT = float(os.environ.get("API_TIMEOUT", "10"))
DEFAULT_MAX_RETRIES = int(os.environ.get("API_MAX_RETRIES", "3"))


class APIError(Exception):
    """Raised for non-retryable API failures (e.g. 4xx client errors)."""

    def __init__(self, message: str, status_code: Optional[int] = None):
        super().__init__(message)
        self.status_code = status_code


class RetryableAPIError(Exception):
    """Raised for failures that should trigger a retry (5xx, 429, network errors)."""

    def __init__(self, message: str, status_code: Optional[int] = None):
        super().__init__(message)
        self.status_code = status_code


class AsyncAPIClient:
    """Async wrapper around httpx.AsyncClient with retry + backoff via tenacity."""

    def __init__(
        self,
        base_url: str = DEFAULT_BASE_URL,
        api_key: Optional[str] = None,
        timeout: float = DEFAULT_TIMEOUT,
        max_retries: int = DEFAULT_MAX_RETRIES,
    ) -> None:
        api_key = api_key or os.environ.get("API_KEY")
        if not api_key:
            raise RuntimeError(
                "No API key provided. Pass api_key=... or set the API_KEY "
                "environment variable."
            )

        self.max_retries = max_retries
        self.client = httpx.AsyncClient(
            base_url=base_url.rstrip("/"),
            timeout=timeout,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
        )

    async def aclose(self) -> None:
        await self.client.aclose()

    async def __aenter__(self) -> "AsyncAPIClient":
        return self

    async def __aexit__(self, *exc_info) -> None:
        await self.aclose()

    # -- core request logic, wrapped per-call with tenacity retry -----------
    async def _request_once(
        self,
        method: str,
        endpoint: str,
        payload: Optional[dict[str, Any]],
        params: Optional[dict[str, Any]],
    ) -> Optional[dict[str, Any]]:
        try:
            response = await self.client.request(method, endpoint, json=payload, params=params)
        except httpx.RequestError as e:
            raise RetryableAPIError(f"Network error: {e}") from e

        if response.is_success:
            logger.info("Success: %s %s -> %s", method, endpoint, response.status_code)
            if not response.content:
                return None
            return response.json()

        # 429 and 5xx are retryable; other 4xx are not
        if response.status_code == 429 or response.status_code >= 500:
            raise RetryableAPIError(
                f"Retryable status {response.status_code}: {response.text}",
                status_code=response.status_code,
            )

        raise APIError(
            f"Client error {response.status_code}: {response.text}",
            status_code=response.status_code,
        )

    async def send_request(
        self,
        method: str,
        endpoint: str,
        payload: Optional[dict[str, Any]] = None,
        params: Optional[dict[str, Any]] = None,
    ) -> Optional[dict[str, Any]]:
        """Send a request, retrying with exponential backoff + jitter on transient failures."""

        retrying = retry(
            stop=stop_after_attempt(self.max_retries),
            wait=wait_exponential_jitter(initial=1, max=20),
            retry=retry_if_exception_type(RetryableAPIError),
            before_sleep=before_sleep_log(logger, logging.WARNING),
            reraise=True,
        )
        wrapped = retrying(self._request_once)

        try:
            return await wrapped(method, endpoint, payload, params)
        except RetryError as e:
            raise RetryableAPIError(f"Max retries ({self.max_retries}) exceeded: {e}") from e

    # -- convenience wrappers ------------------------------------------------
    async def get_resource(self, resource_id: str) -> Optional[dict[str, Any]]:
        return await self.send_request("GET", f"/resources/{resource_id}")

    async def list_resources(self, query_params: Optional[dict[str, Any]] = None) -> Optional[dict[str, Any]]:
        return await self.send_request("GET", "/resources", params=query_params)

    async def create_resource(self, data: dict[str, Any]) -> Optional[dict[str, Any]]:
        return await self.send_request("POST", "/resources", payload=data)

    async def update_resource(self, resource_id: str, data: dict[str, Any]) -> Optional[dict[str, Any]]:
        return await self.send_request("PUT", f"/resources/{resource_id}", payload=data)

    async def delete_resource(self, resource_id: str) -> Optional[dict[str, Any]]:
        return await self.send_request("DELETE", f"/resources/{resource_id}")
