import asyncio
import logging

from config import Settings
from mercari.browser import BrowserManager
from mercari.interceptor import ResponseInterceptor
from models.item import Item
from storage.urls import UrlStorage, SearchUrlRow
from telegram.bot import TelegramNotifier

logger = logging.getLogger(__name__)

MAX_FETCH_RETRIES = 3
RETRY_DELAY_SECONDS = 2


class MercariWatcher:
    def __init__(
        self,
        settings: Settings,
        url_storage: UrlStorage,
        telegram: TelegramNotifier,
        browser: BrowserManager,
        interceptor: ResponseInterceptor,
    ) -> None:
        self._settings = settings
        self._url_storage = url_storage
        self._telegram = telegram
        self._browser = browser
        self._interceptor = interceptor
        self._stop = False
        self._force_reload = False
        self._pending_items: list[tuple[Item, str, str]] = []  # (item, chat_id, search_name)
        self._seen_ids: set[str] = set()

    def stop(self) -> None:
        self._stop = True

    async def run(self) -> None:
        await self._browser.start()

        while not self._stop:
            urls = self._url_storage.get_active_urls()
            for url_row in urls:
                try:
                    items = await self._fetch_items(url_row)
                    for item in items:
                        self._seen_ids.add(item.id)
                    logger.info(
                        "Snapshot for URL #%s: %s items", url_row.id, len(items),
                    )
                except Exception as exc:
                    logger.warning("Snapshot failed for URL #%s: %s", url_row.id, exc)

            if self._stop:
                break

            logger.info("Waiting %s seconds...", self._settings.check_interval)
            try:
                await asyncio.wait_for(
                    self._wait_for_stop(),
                    timeout=self._settings.check_interval,
                )
                if self._stop:
                    break
            except asyncio.TimeoutError:
                pass

            if self._stop:
                break

            for url_row in urls:
                if self._stop:
                    break
                try:
                    items = await self._fetch_items(url_row)
                    await self._process_items(items, url_row)
                except Exception:
                    logger.exception("Watch failed for URL #%s", url_row.id)
                    await self._try_reconnect()

            if self._pending_items:
                logger.info("Retrying %s pending notifications...", len(self._pending_items))
                still_pending: list[tuple[Item, str, str]] = []
                for item, chat_id, search_name in self._pending_items:
                    sent = await self._telegram.send_item(chat_id, item, search_name)
                    if sent:
                        logger.info("Pending notification sent for item %s", item.id)
                    else:
                        still_pending.append((item, chat_id, search_name))
                self._pending_items = still_pending
                if still_pending:
                    logger.warning("%s items still pending", len(still_pending))

    async def _wait_for_stop(self) -> None:
        while not self._stop and not self._force_reload:
            await asyncio.sleep(0.5)
        self._force_reload = False

    async def _fetch_items(self, url_row: SearchUrlRow) -> list[Item]:
        last_error: Exception | None = None

        for attempt in range(1, MAX_FETCH_RETRIES + 1):
            try:
                if not self._browser.is_running:
                    await self._browser.reconnect()
                return await self._browser.fetch_url(url_row.url)
            except (TimeoutError, RuntimeError) as exc:
                last_error = exc
                logger.warning(
                    "API response not found for URL #%s (attempt %s/%s): %s",
                    url_row.id, attempt, MAX_FETCH_RETRIES, exc,
                )
            except Exception as exc:
                last_error = exc
                logger.error(
                    "Browser error fetching URL #%s (attempt %s/%s): %s",
                    url_row.id, attempt, MAX_FETCH_RETRIES, exc,
                )
                await self._try_reconnect()

            if attempt < MAX_FETCH_RETRIES:
                await asyncio.sleep(RETRY_DELAY_SECONDS)

        raise RuntimeError(f"Failed to fetch items for URL #{url_row.id}") from last_error

    async def _process_items(
        self,
        current_items: list[Item],
        url_row: SearchUrlRow,
    ) -> None:
        for item in current_items:
            if item.id in self._seen_ids:
                continue
            self._seen_ids.add(item.id)

            if not self._settings.is_price_allowed(item.price):
                logger.info("Skipping item %s: price %s exceeds MAX_PRICE", item.id, item.price)
                continue

            logger.info("New item detected %s", item.id)
            sent = await self._telegram.send_item(url_row.user_chat_id, item, url_row.name)
            if sent:
                logger.info(
                    "Sent notification for item %s to user %s [%s]",
                    item.id, url_row.user_chat_id, url_row.name,
                )
            else:
                logger.error("Telegram not sent for item %s — added to retry queue", item.id)
                self._pending_items.append((item, url_row.user_chat_id, url_row.name))

    def force_reload(self) -> None:
        self._force_reload = True

    async def _try_reconnect(self) -> None:
        try:
            await self._browser.reconnect()
        except Exception:
            logger.exception("Browser reconnect failed")