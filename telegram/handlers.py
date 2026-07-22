import asyncio
import logging

from storage.urls import UrlStorage
from mercari.watcher import MercariWatcher
from telegram.messages import HELP_TEXT, format_url_list, format_stats

logger = logging.getLogger(__name__)


def _parse_add_input(text: str) -> tuple[str, str | None]:
    """Разбирает ввод: 'url | имя' или просто 'url'. Возвращает (url, имя)."""
    if " | " in text:
        parts = text.split(" | ", maxsplit=1)
        return parts[0].strip(), parts[1].strip()
    return text.strip(), None


def make_handlers(url_storage: UrlStorage, watcher: MercariWatcher) -> dict:
    """Создаёт словарь обработчиков команд для TelegramNotifier."""

    def cmd_help(_arg: str, _chat_id: str) -> str:
        return HELP_TEXT

    def cmd_add(url: str, chat_id: str) -> str:
        if not url:
            return "❌ Укажи URL. Пример:\n/add https://jp.mercari.com/en/search?... | Кроссовки Nike"
        if not url.startswith("https://jp.mercari.com"):
            return "❌ URL должен быть с jp.mercari.com"

        clean_url, name = _parse_add_input(url)
        if not clean_url:
            return "❌ Укажи URL. Пример:\n/add https://jp.mercari.com/en/search?... | Кроссовки Nike"

        is_new, url_id = url_storage.add(clean_url, chat_id, name)
        if is_new:
            watcher.force_reload()
            display_name = name or clean_url
            return f"✅ URL #{url_id} добавлен\n📌 Имя: {display_name}\n\nBootstrap будет выполнен при следующей проверке"
        return f"ℹ️ URL уже существует (ID: {url_id})"

    def cmd_remove(arg: str, chat_id: str) -> str:
        if not arg or not arg.isdigit():
            return "❌ Укажи ID URL для удаления. Пример:\n/remove 2"
        url_id = int(arg)
        if url_storage.remove(url_id, chat_id):
            return f"🗑 URL #{url_id} удалён"
        return f"❌ URL #{url_id} не найден"

    def cmd_rename(arg: str, chat_id: str) -> str:
        """/rename id | новое имя"""
        if not arg or " | " not in arg:
            return "❌ Укажи ID и новое имя. Пример:\n/rename 2 | Кроссовки Adidas"
        id_part, new_name = arg.split(" | ", maxsplit=1)
        if not id_part.isdigit() or not new_name.strip():
            return "❌ Укажи ID и новое имя. Пример:\n/rename 2 | Кроссовки Adidas"

        # Обновляем имя в БД
        url_id = int(id_part)
        name = new_name.strip()
        try:
            conn = url_storage.conn
            conn.execute(
                "UPDATE search_urls SET name = ? WHERE id = ? AND user_chat_id = ?",
                (name, url_id, chat_id),
            )
            conn.commit()
            return f"✏️ URL #{url_id} переименован в: {name}"
        except Exception as exc:
            return f"❌ Ошибка: {exc}"

    def cmd_list(_arg: str, chat_id: str) -> str:
        urls = url_storage.get_user_urls(chat_id)
        return format_url_list(urls, url_storage.count_items)

    def cmd_stats(_arg: str, chat_id: str) -> str:
        urls = url_storage.get_user_urls(chat_id)
        return format_stats(urls, url_storage.count_items)

    def cmd_reload(_arg: str, _chat_id: str) -> str:
        watcher.force_reload()
        return "🔄 Принудительная перезагрузка запущена"

    return {
        "/help": cmd_help,
        "/add": cmd_add,
        "/remove": cmd_remove,
        "/rename": cmd_rename,
        "/list": cmd_list,
        "/stats": cmd_stats,
        "/reload": cmd_reload,
    }