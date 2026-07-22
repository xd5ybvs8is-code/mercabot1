import asyncio
import logging
from typing import Any

import aiohttp

logger = logging.getLogger(__name__)

TELEGRAM_API_URL = "https://api.telegram.org/bot{token}/{method}"
DEFAULT_TIMEOUT = aiohttp.ClientTimeout(total=15)
MAX_RETRIES = 2


def _api_url(token: str, method: str) -> str:
    return TELEGRAM_API_URL.format(token=token, method=method)


class TelegramClient:
    """Low-level Telegram Bot API client."""

    def __init__(self, token: str) -> None:
        self._token = token
        self._session: aiohttp.ClientSession | None = None

    async def start(self) -> None:
        self._session = aiohttp.ClientSession(timeout=DEFAULT_TIMEOUT)

    async def close(self) -> None:
        if self._session is not None:
            await self._session.close()
            self._session = None

    @property
    def session(self) -> aiohttp.ClientSession:
        if self._session is None:
            raise RuntimeError("TelegramClient is not started")
        return self._session

    async def call_api(self, method: str, payload: dict[str, Any]) -> bool:
        """POST-запрос (sendMessage и т.д.). Возвращает True при 200."""
        url = _api_url(self._token, method)
        for attempt in range(1, MAX_RETRIES + 1):
            try:
                async with self.session.post(url, json=payload) as response:
                    if response.status == 200:
                        return True
                    body = await response.text()
                    logger.error(
                        "Telegram API error (attempt %s/%s): %s %s",
                        attempt, MAX_RETRIES, response.status, body,
                    )
            except (asyncio.TimeoutError, aiohttp.ClientError) as exc:
                logger.error(
                    "Telegram request failed (attempt %s/%s): %s",
                    attempt, MAX_RETRIES, exc,
                )
            if attempt < MAX_RETRIES:
                await asyncio.sleep(1)
        return False

    async def call_api_raw(self, method: str, params: dict[str, Any]) -> dict[str, Any] | None:
        """GET-запрос (getUpdates). Возвращает JSON или None."""
        url = _api_url(self._token, method)
        for attempt in range(1, MAX_RETRIES + 1):
            try:
                async with self.session.get(url, params=params) as response:
                    if response.status == 200:
                        return await response.json()
                    log_level = logger.warning if attempt < MAX_RETRIES else logger.error
                    log_level(
                        "Telegram API error %s (attempt %s/%s): %s",
                        method, attempt, MAX_RETRIES, response.status,
                    )
            except (asyncio.TimeoutError, aiohttp.ClientError) as exc:
                log_level = logger.warning if attempt < MAX_RETRIES else logger.error
                log_level(
                    "Telegram request failed %s (attempt %s/%s): %s",
                    method, attempt, MAX_RETRIES, exc,
                )
            if attempt < MAX_RETRIES:
                await asyncio.sleep(1)
        return None
