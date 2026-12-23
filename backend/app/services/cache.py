import json
import os
import sqlite3
from contextlib import closing
from typing import Any, Optional

from app.core.config import CACHE_DB_PATH


class Cache:
    """Persistent key/value store (JSON values) in a SQLite file."""

    def __init__(self, path: str = CACHE_DB_PATH):
        self.path = path

    def _connect(self) -> sqlite3.Connection:
        # A connection per call keeps this safe to use from FastAPI's worker threads.
        os.makedirs(os.path.dirname(os.path.abspath(self.path)), exist_ok=True)
        connection = sqlite3.connect(self.path, timeout=30)
        connection.execute("CREATE TABLE IF NOT EXISTS cache (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
        return connection

    def get(self, key: str) -> Optional[Any]:
        with closing(self._connect()) as connection:
            row = connection.execute("SELECT value FROM cache WHERE key = ?", (key,)).fetchone()
        return json.loads(row[0]) if row else None

    def set(self, key: str, value: Any) -> None:
        with closing(self._connect()) as connection, connection:
            connection.execute("INSERT OR REPLACE INTO cache VALUES (?, ?)", (key, json.dumps(value)))
