from typing import Any

# Reply keyboard layout
MAIN_KEYBOARD: list[list[dict[str, str]]] = [
    [{"text": "📋 Список"}, {"text": "📊 Статистика"}],
    [{"text": "➕ Добавить URL"}, {"text": "❌ Удалить URL"}],
    [{"text": "🔄 Перезагрузить"}, {"text": "❓ Помощь"}],
]

KEYBOARD_MARKUP: dict[str, Any] = {
    "keyboard": MAIN_KEYBOARD,
    "resize_keyboard": True,
    "one_time_keyboard": False,
}


def build_keyboard_markup() -> dict[str, Any]:
    return KEYBOARD_MARKUP


# Map button text → internal command
BUTTON_ACTIONS: dict[str, str] = {
    "📋 Список": "/list",
    "📊 Статистика": "/stats",
    "➕ Добавить URL": "__await_add__",
    "❌ Удалить URL": "__await_remove__",
    "🔄 Перезагрузить": "/reload",
    "❓ Помощь": "/help",
}