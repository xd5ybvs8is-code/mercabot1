import asyncio
import logging
import signal
import sys
from pathlib import Path

from config import load_settings
from mercari.browser import BrowserManager
from mercari.interceptor import ResponseInterceptor
from mercari.watcher import MercariWatcher
from storage.connection import DatabaseConnection
from storage.urls import UrlStorage
from telegram.bot import TelegramNotifier
from telegram.handlers import make_handlers
from telegram.messages import STARTUP_MESSAGE, SHUTDOWN_MESSAGE

BASE_DIR = Path(__file__).resolve().parent


def setup_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="[%(levelname)s] %(message)s",
    )


def _install_signal_handlers(loop: asyncio.AbstractEventLoop, watcher: MercariWatcher) -> None:
    def request_shutdown() -> None:
        logging.getLogger(__name__).info("Shutdown requested")
        watcher.stop()

    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, request_shutdown)
        except NotImplementedError:
            signal.signal(sig, lambda _signum, _frame: request_shutdown())


async def _notify_all_users(
    telegram: TelegramNotifier,
    url_storage: UrlStorage,
    text: str,
) -> None:
    """Sends a message to all users who have URLs in the database."""
    for chat_id in url_storage.get_all_user_chat_ids():
        await telegram.send_message(chat_id, text)


async def main() -> None:
    setup_logging()
    logger = logging.getLogger(__name__)

    try:
        settings = load_settings()
    except ValueError as exc:
        logger.error("%s", exc)
        sys.exit(1)

    # ── Infrastructure ────────────────────────────────────────────
    db = DatabaseConnection(settings.db_path)
    url_storage = UrlStorage(db)
    interceptor = ResponseInterceptor()
    browser = BrowserManager(interceptor)
    telegram = TelegramNotifier(settings.telegram_token)
    watcher = MercariWatcher(settings, url_storage, telegram, browser, interceptor)

    # ── Register Telegram command handlers ───────────────────────
    handlers = make_handlers(url_storage, watcher)
    telegram.register_commands(handlers)

    # ── Start ────────────────────────────────────────────────────
    loop = asyncio.get_running_loop()
    _install_signal_handlers(loop, watcher)

    db.connect()
    await telegram.start()

    stop_event = asyncio.Event()
    poll_task = asyncio.create_task(telegram.poll_commands(stop_event))

    await _notify_all_users(telegram, url_storage, STARTUP_MESSAGE)
    logger.info("Bot started. Users can interact via Telegram.")

    try:
        await watcher.run()
    finally:
        await _notify_all_users(telegram, url_storage, SHUTDOWN_MESSAGE)

        stop_event.set()
        await poll_task
        await browser.close()
        await telegram.close()
        db.close()
        logger.info("Shutdown complete")


if __name__ == "__main__":
    asyncio.run(main())