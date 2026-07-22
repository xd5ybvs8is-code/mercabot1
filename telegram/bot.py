import asyncio
import logging
from collections.abc import Callable
from typing import Any

from telegram.client import TelegramClient
from telegram.keyboard import build_keyboard_markup, BUTTON_ACTIONS
from telegram.messages import format_item_notification
from models.item import Item

logger = logging.getLogger(__name__)

POLL_INTERVAL = 2.0

# Тип обработчика: (аргумент, chat_id) → текст ответа
CommandHandler = Callable[[str, str], str]


class TelegramNotifier:
    """High-level bot: message sending, command polling, button routing."""

    def __init__(self, token: str) -> None:
        self._client = TelegramClient(token)
        self._offset: int | None = None
        self._command_handlers: dict[str, CommandHandler] = {}
        # Ожидание ввода: {chat_id: {"phase": "add_name"} | {"phase": "add_url", "name": "..."} | {"phase": "remove"}}
        self._awaiting: dict[str, dict[str, str]] = {}

    async def start(self) -> None:
        await self._client.start()

    async def close(self) -> None:
        await self._client.close()

    def register_commands(self, handlers: dict[str, CommandHandler]) -> None:
        self._command_handlers.update(handlers)

    # ── Sending messages ─────────────────────────────────────────

    async def send_message(
        self,
        chat_id: str,
        text: str,
        disable_preview: bool = True,
        show_keyboard: bool = True,
    ) -> bool:
        payload: dict[str, Any] = {
            "chat_id": chat_id,
            "text": text,
            "disable_web_page_preview": disable_preview,
        }
        if show_keyboard:
            payload["reply_markup"] = build_keyboard_markup()
        return await self._client.call_api("sendMessage", payload)

    async def send_item(self, chat_id: str, item: Item, search_name: str = "") -> bool:
        return await self.send_message(
            chat_id,
            format_item_notification(item, search_name),
            disable_preview=False,
            show_keyboard=False,
        )

    # ── Long-polling ─────────────────────────────────────────────

    async def poll_commands(self, stop_event: asyncio.Event) -> None:
        logger.info("Command polling started")
        while not stop_event.is_set():
            try:
                await self._fetch_and_handle_updates()
            except Exception:
                logger.exception("Error while polling commands")
            await asyncio.sleep(POLL_INTERVAL)
        logger.info("Command polling stopped")

    async def _fetch_and_handle_updates(self) -> None:
        params: dict[str, Any] = {
            "timeout": 10,
            "allowed_updates": ["message"],
        }
        if self._offset is not None:
            params["offset"] = self._offset

        data = await self._client.call_api_raw("getUpdates", params)
        if data is None:
            return

        for update in data.get("result", []):
            self._offset = update.get("update_id", 0) + 1
            message = update.get("message")
            if message is None:
                continue
            chat_id = message.get("chat", {}).get("id")
            if not chat_id:
                continue
            await self._handle_message(str(chat_id), message)

    async def _handle_message(self, chat_id: str, message: dict[str, Any]) -> None:
        text = (message.get("text") or "").strip()
        if not text:
            return

        # ── Awaiting input state ────────────────────────────────
        state = self._awaiting.get(chat_id)

        if state and state.get("phase") == "add_name":
            # Пользователь прислал имя → запоминаем, просим URL
            name = text
            self._awaiting[chat_id] = {"phase": "add_url", "name": name}
            await self.send_message(
                chat_id,
                "🔗 Отлично! Теперь отправьте URL для этого поиска.\n\n"
                f"Имя: <b>{name}</b>\n\n"
                "Пример:\n"
                "https://jp.mercari.com/en/search?category_id=7021",
            )
            return

        if state and state.get("phase") == "add_url":
            # Пользователь прислал URL → вызываем /add с "url | имя"
            name = state.get("name", "")
            url = text
            del self._awaiting[chat_id]
            # Собираем как "url | имя" для существующего обработчика /add
            full_input = f"{url} | {name}" if name else url
            await self._run_handler("/add", full_input, chat_id)
            return

        if state and state.get("phase") == "remove":
            # Пользователь прислал ID → вызываем /remove
            del self._awaiting[chat_id]
            await self._run_handler("/remove", text, chat_id)
            return

        # ── Button press ────────────────────────────────────────
        action = BUTTON_ACTIONS.get(text)
        if action == "__await_add__":
            self._awaiting[chat_id] = {"phase": "add_name"}
            await self.send_message(
                chat_id,
                "✏️ Придумайте имя для этого поиска.\n\n"
                "Например:\n"
                "Кроссовки Nike",
            )
            return

        if action == "__await_remove__":
            self._awaiting[chat_id] = {"phase": "remove"}
            await self.send_message(
                chat_id,
                "🗑 Отправьте ID URL, который нужно удалить.\n\n"
                "ID можно узнать через кнопку 📋 Список",
            )
            return

        if action is not None:
            await self._run_handler(action, "", chat_id)
            return

        # ── Plain text as command ───────────────────────────────
        await self._handle_command_text(chat_id, text)

    async def _handle_command_text(self, chat_id: str, text: str) -> None:
        parts = text.split(maxsplit=1)
        command = parts[0].lower()
        argument = parts[1].strip() if len(parts) > 1 else ""
        await self._run_handler(command, argument, chat_id)

    async def _run_handler(self, command: str, argument: str, chat_id: str) -> None:
        handler = self._command_handlers.get(command)
        if handler is None:
            await self.send_message(
                chat_id,
                f"❌ Неизвестная команда: {command}\n\n"
                "Используй кнопки внизу или /help для справки.",
            )
            return
        try:
            response = handler(argument, chat_id)
            await self.send_message(chat_id, response)
        except Exception as exc:
            logger.exception("Command handler error for %s", command)
            await self.send_message(chat_id, f"❌ Ошибка: {exc}")