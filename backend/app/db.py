"""SQLite persistence: sessions, participants and text messages.

Only text is stored. Raw audio and webcam frames are never persisted.
Participant tokens are stored as SHA-256 hashes.
"""
from __future__ import annotations

import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions (
    code        TEXT PRIMARY KEY,
    created_at  REAL NOT NULL,
    expires_at  REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS participants (
    token_hash   TEXT PRIMARY KEY,
    session_code TEXT NOT NULL REFERENCES sessions(code) ON DELETE CASCADE,
    role         TEXT NOT NULL CHECK (role IN ('audio', 'visual')),
    name         TEXT NOT NULL,
    created_at   REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS messages (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    session_code TEXT NOT NULL REFERENCES sessions(code) ON DELETE CASCADE,
    sender_role  TEXT NOT NULL,
    sender_name  TEXT NOT NULL,
    kind         TEXT NOT NULL CHECK (kind IN ('text', 'speech', 'gesture')),
    text         TEXT NOT NULL,
    gesture      TEXT,
    confidence   REAL,
    created_at   REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_messages_session ON messages(session_code, id);
CREATE INDEX IF NOT EXISTS idx_participants_session ON participants(session_code);
"""


class Database:
    def __init__(self, path: Path | str):
        self.path = str(path)
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        # A single shared connection guarded by a lock keeps things simple and
        # works for both file and in-memory databases under the threading server.
        self._conn = sqlite3.connect(self.path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA foreign_keys = ON")
        if self.path != ":memory:":
            self._conn.execute("PRAGMA journal_mode = WAL")
        self._conn.executescript(SCHEMA)
        self._conn.commit()

    @contextmanager
    def tx(self):
        with self._lock:
            try:
                yield self._conn
                self._conn.commit()
            except Exception:
                self._conn.rollback()
                raise

    def query(self, sql: str, params=()) -> list[sqlite3.Row]:
        with self._lock:
            return self._conn.execute(sql, params).fetchall()

    def close(self) -> None:
        with self._lock:
            self._conn.close()
