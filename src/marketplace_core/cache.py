"""Tiny SQLite-backed cache.

Used to avoid re-fetching seller profiles (one request each) and to persist
downloaded photos / OCR results between pipeline runs. Values are stored as
JSON, keyed by ``(namespace, key)``.

Set ``VINTED_CACHE_DIR`` to override the default location
(``~/.cache/vinted-deals``).
"""

from __future__ import annotations

import contextlib
import json
import os
import sqlite3
import time
from pathlib import Path
from typing import Any


def default_cache_dir() -> Path:
    env = os.environ.get("VINTED_CACHE_DIR")
    if env:
        return Path(env).expanduser()
    return Path.home() / ".cache" / "vinted-deals"


class Cache:
    """A minimal JSON SQLite cache with optional per-entry TTL."""

    def __init__(self, path: str | os.PathLike | None = None) -> None:
        self.path = Path(path) if path else default_cache_dir() / "cache.sqlite3"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(
            str(self.path), check_same_thread=False, timeout=30.0
        )
        # WAL + a generous busy timeout so several processes can share one
        # cache file (e.g. a Vinted watcher and a Depop watcher running on a
        # schedule out of the same SQLite state).
        with contextlib.suppress(sqlite3.OperationalError):  # e.g. read-only fs
            self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute("PRAGMA busy_timeout=30000")
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS cache (
                ns         TEXT NOT NULL,
                key        TEXT NOT NULL,
                value      TEXT NOT NULL,
                expires_at REAL,
                PRIMARY KEY (ns, key)
            )
            """
        )
        self._conn.commit()

    def get(self, ns: str, key: str) -> Any | None:
        row = self._conn.execute(
            "SELECT value, expires_at FROM cache WHERE ns = ? AND key = ?", (ns, key)
        ).fetchone()
        if row is None:
            return None
        value, expires_at = row
        if expires_at is not None and expires_at < time.time():
            self.delete(ns, key)
            return None
        try:
            return json.loads(value)
        except json.JSONDecodeError:
            return None

    def set(self, ns: str, key: str, value: Any, *, ttl: float | None = None) -> None:
        expires_at = time.time() + ttl if ttl is not None else None
        self._conn.execute(
            "INSERT OR REPLACE INTO cache (ns, key, value, expires_at) VALUES (?, ?, ?, ?)",
            (ns, key, json.dumps(value), expires_at),
        )
        self._conn.commit()

    def get_or_set(self, ns: str, key: str, factory, *, ttl: float | None = None) -> Any:
        cached = self.get(ns, key)
        if cached is not None:
            return cached
        value = factory()
        self.set(ns, key, value, ttl=ttl)
        return value

    def delete(self, ns: str, key: str) -> None:
        self._conn.execute("DELETE FROM cache WHERE ns = ? AND key = ?", (ns, key))
        self._conn.commit()

    def keys(self, ns: str) -> list[str]:
        """All keys present in a namespace."""
        rows = self._conn.execute("SELECT key FROM cache WHERE ns = ?", (ns,)).fetchall()
        return [r[0] for r in rows]

    def close(self) -> None:
        self._conn.close()
