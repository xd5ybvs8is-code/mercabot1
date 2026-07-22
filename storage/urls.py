import logging
import time
from typing import NamedTuple

from storage.connection import DatabaseConnection

logger = logging.getLogger(__name__)


class SearchUrlRow(NamedTuple):
    id: int
    url: str
    name: str
    user_chat_id: str
    active: bool
    added_at: int


class UrlStorage:
    """CRUD operations for search_urls table."""

    def __init__(self, db: DatabaseConnection) -> None:
        self._db = db

    @property
    def conn(self):
        return self._db.conn

    def add(self, url: str, user_chat_id: str, name: str | None = None) -> tuple[bool, int]:
        """Добавляет URL для пользователя. Возвращает (добавлен_ли_новый, id)."""
        if not name:
            name = url
        try:
            cursor = self.conn.execute(
                "INSERT INTO search_urls (url, name, user_chat_id, active, added_at) VALUES (?, ?, ?, 1, ?)",
                (url, name, user_chat_id, int(time.time())),
            )
            self.conn.commit()
            return True, cursor.lastrowid  # type: ignore[return-value]
        except Exception:
            row = self.conn.execute(
                "SELECT id FROM search_urls WHERE url = ? AND user_chat_id = ?",
                (url, user_chat_id),
            ).fetchone()
            if row is None:
                raise
            return False, row[0]

    def remove(self, url_id: int, user_chat_id: str) -> bool:
        cursor = self.conn.execute(
            "DELETE FROM search_urls WHERE id = ? AND user_chat_id = ?",
            (url_id, user_chat_id),
        )
        self.conn.commit()
        return cursor.rowcount > 0

    def get_active_urls(self) -> list[SearchUrlRow]:
        rows = self.conn.execute(
            "SELECT id, url, name, user_chat_id, active, added_at FROM search_urls WHERE active = 1 ORDER BY id"
        ).fetchall()
        return [SearchUrlRow(*row) for row in rows]

    def get_user_urls(self, user_chat_id: str) -> list[SearchUrlRow]:
        rows = self.conn.execute(
            "SELECT id, url, name, user_chat_id, active, added_at FROM search_urls WHERE user_chat_id = ? ORDER BY id",
            (user_chat_id,),
        ).fetchall()
        return [SearchUrlRow(*row) for row in rows]

    def get_all_user_chat_ids(self) -> set[str]:
        rows = self.conn.execute(
            "SELECT DISTINCT user_chat_id FROM search_urls WHERE active = 1"
        ).fetchall()
        return {row[0] for row in rows}

    def has_urls(self) -> bool:
        row = self.conn.execute(
            "SELECT 1 FROM search_urls WHERE active = 1 LIMIT 1"
        ).fetchone()
        return row is not None

    def count_items(self, search_url_id: int) -> int:
        row = self.conn.execute(
            "SELECT COUNT(*) FROM items WHERE search_url_id = ?", (search_url_id,)
        ).fetchone()
        return row[0] if row else 0