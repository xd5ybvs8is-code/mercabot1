from models.item import Item
from storage.urls import SearchUrlRow

HELP_TEXT = (
    "🤖 Mercari Watcher Bot\n\n"
    "Команды:\n\n"
    "/add <code><url></code> — добавить URL для отслеживания\n"
    "/add <code><url> | <имя></code> — добавить URL с именем\n"
    "/remove <code><id></code> — удалить URL по ID\n"
    "/rename <code><id> | <новое имя></code> — переименовать URL\n"
    "/list — показать все отслеживаемые URL\n"
    "/stats — статистика по каждому URL\n"
    "/reload — перезагрузить все URL из БД\n"
    "/help — это сообщение\n\n"
    "Пример:\n"
    "<code>/add https://jp.mercari.com/en/search?category_id=7021 | Кроссовки Nike</code>"
)

STARTUP_MESSAGE = (
    "🟢 Mercari Watcher запущен\n\n"
    "Бот начал отслеживать новые объявления."
)

SHUTDOWN_MESSAGE = (
    "🔴 Mercari Watcher остановлен\n\n"
    "Бот завершил работу."
)


def format_item_notification(item: Item, search_name: str) -> str:
    return (
        f"🔍 {search_name}\n\n"
        "🆕 Новое объявление\n\n"
        f"📦 Название:\n{item.title}\n\n"
        f"💴 Цена:\n¥{item.price:,}\n\n"
        f"🔗 Ссылка:\n{item.url}"
    )


def format_url_list(urls: list[SearchUrlRow], count_fn) -> str:
    if not urls:
        return "📭 Нет отслеживаемых URL.\nДобавь через кнопку ➕ Добавить URL"
    lines = ["📋 Твои URL:\n"]
    for row in urls:
        count = count_fn(row.id)
        lines.append(f"✅ #{row.id} — {row.name}")
        lines.append(f"   Товаров найдено: {count}")
    return "\n".join(lines)


def format_stats(urls: list[SearchUrlRow], count_fn) -> str:
    if not urls:
        return "📭 Нет данных"
    lines = ["📊 Статистика:\n"]
    for row in urls:
        count = count_fn(row.id)
        lines.append(f"#{row.id} — {row.name}")
        lines.append(f"   Товаров: {count}")
    return "\n".join(lines)