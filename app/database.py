"""Збереження в SQLite: таблиці, транзакції, параметризовані запити."""
import sqlite3
from contextlib import contextmanager
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS volunteers (
    id   INTEGER PRIMARY KEY,
    name TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS requests (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    title          TEXT NOT NULL,
    description    TEXT NOT NULL DEFAULT '',
    status         TEXT NOT NULL DEFAULT 'NEW'
                   CHECK (status IN ('NEW', 'APPROVED', 'PACKED', 'DELIVERED', 'REJECTED')),
    category       TEXT CHECK (category IN ('food', 'medicine', 'clothes', 'equipment')),
    urgency        TEXT CHECK (urgency IN ('low', 'medium', 'high')),
    responsible_id INTEGER REFERENCES volunteers (id),
    author_id      INTEGER NOT NULL REFERENCES volunteers (id),
    created_at     TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS items (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    request_id INTEGER NOT NULL REFERENCES requests (id),
    name       TEXT NOT NULL,
    quantity   INTEGER NOT NULL CHECK (quantity >= 1),
    unit       TEXT NOT NULL CHECK (unit IN ('pcs', 'pack', 'kg', 'l', 'set'))
);
CREATE TABLE IF NOT EXISTS comments (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    request_id INTEGER NOT NULL REFERENCES requests (id),
    author_id  INTEGER NOT NULL REFERENCES volunteers (id),
    text       TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""

VOLUNTEERS = [(1, "Волонтер А"), (2, "Волонтер Б"), (3, "Волонтер В")]


class Database:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    @contextmanager
    def transaction(self, write=False):
        """Одна операція сервісу – одна транзакція: commit при успіху, rollback при винятку.

        write=True блокує базу для інших записів ще до читання, тому між перевіркою стану
        та записом запит не може змінити інший волонтер (V-05)."""
        conn = sqlite3.connect(self.path, isolation_level=None)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            conn.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            try:
                yield conn
            except BaseException:
                conn.execute("ROLLBACK")
                raise
            conn.execute("COMMIT")
        finally:
            conn.close()

    def init(self):
        """Створює таблиці й довідник волонтерів; повторний виклик нічого не дублює."""
        conn = sqlite3.connect(self.path)
        try:
            with conn:
                conn.executescript(SCHEMA)
                conn.executemany("INSERT OR IGNORE INTO volunteers (id, name) VALUES (?, ?)",
                                 VOLUNTEERS)
        finally:
            conn.close()


def select_volunteers(conn):
    return [dict(r) for r in conn.execute("SELECT id, name FROM volunteers ORDER BY id")]
