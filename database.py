"""Small SQLite storage layer for the bot."""

from __future__ import annotations

import os
import sqlite3
from pathlib import Path
from typing import Any
from contextlib import contextmanager


DB_PATH = Path(os.getenv("HB_BOT_DB", Path(__file__).with_name("birthdays.sqlite3")))


def connect() -> sqlite3.Connection:
    connection = sqlite3.connect(DB_PATH, timeout=15)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


@contextmanager
def connection_scope():
    db = connect()
    try:
        with db:
            yield db
    finally:
        db.close()


def init_db() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with connection_scope() as db:
        db.execute("PRAGMA journal_mode = WAL")
        db.executescript("""
            CREATE TABLE IF NOT EXISTS users (
                chat_id INTEGER PRIMARY KEY,
                language TEXT NOT NULL DEFAULT 'en' CHECK(language IN ('ru', 'en')),
                utc_offset_minutes INTEGER NOT NULL DEFAULT 0
                    CHECK(utc_offset_minutes BETWEEN -840 AND 840),
                remind_at TEXT NOT NULL DEFAULT '00:01',
                timezone_set INTEGER NOT NULL DEFAULT 0 CHECK(timezone_set IN (0, 1))
            );
            CREATE TABLE IF NOT EXISTS reminders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                chat_id INTEGER NOT NULL REFERENCES users(chat_id) ON DELETE CASCADE,
                name TEXT NOT NULL,
                month INTEGER NOT NULL CHECK(month BETWEEN 1 AND 12),
                day INTEGER NOT NULL CHECK(day BETWEEN 1 AND 31),
                remind_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS sent_notifications (
                reminder_id INTEGER NOT NULL REFERENCES reminders(id) ON DELETE CASCADE,
                year INTEGER NOT NULL,
                kind TEXT NOT NULL CHECK(kind IN ('week', 'today')),
                PRIMARY KEY(reminder_id, year, kind)
            );
        """)
        columns = {row["name"] for row in db.execute("PRAGMA table_info(users)")}
        if "timezone_set" not in columns:
            db.execute("ALTER TABLE users ADD COLUMN timezone_set INTEGER NOT NULL DEFAULT 0")
            db.execute("UPDATE users SET timezone_set=1 WHERE utc_offset_minutes != 0")


def get_user(chat_id: int) -> dict[str, Any] | None:
    with connection_scope() as db:
        row = db.execute("SELECT * FROM users WHERE chat_id = ?", (chat_id,)).fetchone()
    return dict(row) if row else None


def ensure_user(chat_id: int) -> None:
    with connection_scope() as db:
        db.execute("INSERT OR IGNORE INTO users(chat_id) VALUES (?)", (chat_id,))


def set_language(chat_id: int, language: str) -> None:
    with connection_scope() as db:
        db.execute("INSERT INTO users(chat_id, language) VALUES (?, ?) ON CONFLICT(chat_id) DO UPDATE SET language=excluded.language", (chat_id, language))


def set_timezone(chat_id: int, offset_minutes: int) -> None:
    with connection_scope() as db:
        db.execute("INSERT INTO users(chat_id, utc_offset_minutes, timezone_set) VALUES (?, ?, 1) ON CONFLICT(chat_id) DO UPDATE SET utc_offset_minutes=excluded.utc_offset_minutes, timezone_set=1", (chat_id, offset_minutes))


def set_reminder_time(chat_id: int, remind_at: str) -> None:
    with connection_scope() as db:
        db.execute("INSERT INTO users(chat_id, remind_at) VALUES (?, ?) ON CONFLICT(chat_id) DO UPDATE SET remind_at=excluded.remind_at", (chat_id, remind_at))
        db.execute("UPDATE reminders SET remind_at=? WHERE chat_id=?", (remind_at, chat_id))


def add_reminder(chat_id: int, name: str, month: int, day: int) -> None:
    with connection_scope() as db:
        db.execute("INSERT OR IGNORE INTO users(chat_id) VALUES (?)", (chat_id,))
        db.execute("INSERT OR IGNORE INTO reminders(chat_id, name, month, day, remind_at) VALUES (?, ?, ?, ?, (SELECT remind_at FROM users WHERE chat_id=?))", (chat_id, name, month, day, chat_id))


def get_reminders(chat_id: int) -> list[dict[str, Any]]:
    with connection_scope() as db:
        rows = db.execute("SELECT * FROM reminders WHERE chat_id = ? ORDER BY month, day, name", (chat_id,)).fetchall()
    return [dict(row) for row in rows]


def delete_reminder(chat_id: int, reminder_id: int) -> None:
    with connection_scope() as db:
        cursor = db.execute("DELETE FROM reminders WHERE chat_id = ? AND id = ?", (chat_id, reminder_id))
    if cursor.rowcount == 0:
        raise ValueError("Reminder does not exist")


def unsent_occurrences() -> list[dict[str, Any]]:
    with connection_scope() as db:
        rows = db.execute("""
            SELECT r.*, u.utc_offset_minutes
            FROM reminders r JOIN users u ON u.chat_id = r.chat_id
            ORDER BY r.id
        """).fetchall()
    return [dict(row) for row in rows]


def has_sent(reminder_id: int, year: int, kind: str) -> bool:
    with connection_scope() as db:
        return db.execute("SELECT 1 FROM sent_notifications WHERE reminder_id=? AND year=? AND kind=?", (reminder_id, year, kind)).fetchone() is not None


def mark_sent(reminder_id: int, year: int, kind: str) -> None:
    with connection_scope() as db:
        db.execute("INSERT OR IGNORE INTO sent_notifications(reminder_id, year, kind) VALUES (?, ?, ?)", (reminder_id, year, kind))
