import logging
import sqlite3
from pathlib import Path

logger = logging.getLogger(__name__)

CREATE_TABLE_ITEMS_SQL = """
CREATE TABLE IF NOT EXISTS items (
    item_id TEXT NOT NULL,
    search_url_id INTEGER NOT NULL,
    title TEXT NOT NULL,
    price INTEGER NOT NULL,
    status TEXT NOT NULL,
    url TEXT NOT NULL,
    created_at INTEGER NOT NULL,
    PRIMARY KEY (item_id, search_url_id)
);
"""

CREATE_TABLE_URLS_SQL = """
CREATE TABLE IF NOT EXISTS search_urls (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    url TEXT NOT NULL,
    name TEXT NOT NULL,
    user_chat_id TEXT NOT NULL,
    active INTEGER NOT NULL DEFAULT 1,
    added_at INTEGER NOT NULL,
    UNIQUE(url, user_chat_id)
);
"""


class DatabaseConnection:
    """Manages SQLite connection and schema creation."""

    def __init__(self, db_path: Path) -> None:
        self._db_path = db_path
        self._conn: sqlite3.Connection | None = None

    def connect(self) -> None:
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(self._db_path, check_same_thread=False)
        self._conn.execute("PRAGMA journal_mode=WAL;")
        self._conn.execute(CREATE_TABLE_ITEMS_SQL)
        self._conn.execute(CREATE_TABLE_URLS_SQL)
        self._conn.commit()
        logger.info("Database connected: %s", self._db_path)

    def close(self) -> None:
        if self._conn is not None:
            self._conn.close()
            self._conn = None
            logger.info("Database connection closed")

    @property
    def conn(self) -> sqlite3.Connection:
        if self._conn is None:
            raise RuntimeError("Database is not connected")
        return self._conn