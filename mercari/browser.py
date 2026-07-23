import asyncio
import logging

from playwright.async_api import Browser, BrowserContext, Page, Playwright, async_playwright

from mercari.interceptor import ResponseInterceptor
from mercari.parser import parse_items
from models.item import Item

logger = logging.getLogger(__name__)

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/122.0.0.0 Safari/537.36"
)
NAVIGATION_TIMEOUT_MS = 120_000
RESPONSE_TIMEOUT = 60.0


class BrowserManager:
    def __init__(self, interceptor: ResponseInterceptor) -> None:
        self._interceptor = interceptor
        self._playwright: Playwright | None = None
        self._browser: Browser | None = None
        self._context: BrowserContext | None = None
        self._page: Page | None = None
        self._current_url: str | None = None

    @property
    def page(self) -> Page:
        if self._page is None:
            raise RuntimeError("Browser page is not initialized")
        return self._page

    @property
    def is_running(self) -> bool:
        return self._page is not None and not self._page.is_closed()

    async def start(self) -> None:
        logger.info("Browser started")
        self._playwright = await async_playwright().start()
        self._browser = await self._playwright.chromium.launch(
            headless=True,
            args=["--disable-blink-features=AutomationControlled"],
        )
        self._context = await self._browser.new_context(
            user_agent=USER_AGENT,
            locale="en-US",
            viewport={"width": 1280, "height": 900},
        )
        self._page = await self._context.new_page()
        self._interceptor.attach(self._page)
        self._current_url = None

    async def fetch_url(self, url: str) -> list[Item]:
        """Переходит на URL, ждёт API-ответ, возвращает товары."""
        generation = self._interceptor.prepare_for_reload()
        self._interceptor.mark_ready()

        if url == self._current_url:
            # Тот же URL — просто перезагружаем страницу
            logger.info("Reloading current URL: %s", url)
            await self.page.reload(wait_until="load", timeout=NAVIGATION_TIMEOUT_MS)
        else:
            # Новый URL — навигация
            logger.info("Navigating to %s", url)
            await self.page.goto(url, wait_until="load", timeout=NAVIGATION_TIMEOUT_MS)
            self._current_url = url

        logger.info("Waiting for search API response...")
        data = await self._interceptor.wait_for_response(generation, timeout=RESPONSE_TIMEOUT)
        items = parse_items(data)
        logger.info("Fetched %s items from %s", len(items), url)
        return items

    async def reconnect(self) -> None:
        logger.warning("Reconnecting browser")
        await self._cleanup_browser()
        await self.start()

    async def close(self) -> None:
        await self._cleanup_browser()
        logger.info("Browser closed")

    async def _cleanup_browser(self) -> None:
        # Сбрасываем interceptor, чтобы attach() заново повесил обработчик
        # response на новую страницу. Без этого после reconnect() обработчик
        # остаётся привязанным к закрытой странице, и API-ответы не ловятся.
        self._interceptor.reset()
        if self._page is not None:
            try:
                await self._page.close()
            except Exception:
                pass
        self._page = None
        self._current_url = None

        if self._context is not None:
            try:
                await self._context.close()
            except Exception:
                pass
        self._context = None

        if self._browser is not None:
            try:
                await self._browser.close()
            except Exception:
                pass
        self._browser = None

        if self._playwright is not None:
            try:
                await self._playwright.stop()
            except Exception:
                pass
        self._playwright = None