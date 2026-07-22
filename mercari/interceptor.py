import asyncio
import logging
from typing import Any

from playwright.async_api import Page, Response

logger = logging.getLogger(__name__)

SEARCH_API_FRAGMENT = "entities:search"
DEFAULT_RESPONSE_TIMEOUT = 30.0


class ResponseInterceptor:
    def __init__(self) -> None:
        self._latest_response: dict[str, Any] | None = None
        self._response_event = asyncio.Event()
        self._generation = 0
        self._response_generation = -1
        self._ready = False
        self._attached = False

    @property
    def latest_response(self) -> dict[str, Any] | None:
        return self._latest_response

    def attach(self, page: Page) -> None:
        if self._attached:
            return
        page.on("response", self._on_response)
        self._attached = True
        logger.info("Response interceptor attached")

    def prepare_for_reload(self) -> int:
        self._response_event.clear()
        self._latest_response = None
        self._response_generation = -1
        self._ready = False
        self._generation += 1
        return self._generation

    def mark_ready(self) -> None:
        self._ready = True

    def reset(self) -> None:
        self._attached = False
        self._ready = False
        self._response_event.clear()
        self._latest_response = None
        self._response_generation = -1

    async def wait_for_response(
        self,
        generation: int,
        timeout: float = DEFAULT_RESPONSE_TIMEOUT,
    ) -> dict[str, Any]:
        try:
            await asyncio.wait_for(self._response_event.wait(), timeout=timeout)
        except asyncio.TimeoutError as exc:
            raise TimeoutError(
                f"Timed out waiting for {SEARCH_API_FRAGMENT} response"
            ) from exc

        if self._response_generation != generation:
            raise RuntimeError("Stale search response received after reload")

        if self._latest_response is None:
            raise RuntimeError("Search response event set but payload is empty")

        return self._latest_response

    async def _on_response(self, response: Response) -> None:
        if not self._ready:
            return

        if SEARCH_API_FRAGMENT not in response.url:
            return

        if response.status != 200:
            logger.warning(
                "Search API returned non-200 status: %s %s",
                response.status,
                response.url,
            )
            return

        try:
            data = await response.json()
        except Exception as exc:
            logger.error("Failed to parse search API JSON: %s", exc)
            return

        self._latest_response = data
        self._response_generation = self._generation
        self._response_event.set()
        logger.info("Search API intercepted")
