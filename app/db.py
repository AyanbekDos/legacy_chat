import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Dict, Iterable, Optional

from .config import DATABASE_PATH


def _ensure_parent():
    Path(DATABASE_PATH).parent.mkdir(parents=True, exist_ok=True)


def get_connection() -> sqlite3.Connection:
    _ensure_parent()
    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    return conn


@contextmanager
def db_cursor():
    conn = get_connection()
    cursor = conn.cursor()
    try:
        yield cursor
        conn.commit()
    finally:
        cursor.close()
        conn.close()


def init_db():
    with db_cursor() as cur:
        cur.executescript(
            """
            CREATE TABLE IF NOT EXISTS personas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                phone TEXT UNIQUE NOT NULL,
                relation TEXT,
                story TEXT,
                status TEXT NOT NULL DEFAULT 'new',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS uploads (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                persona_id INTEGER NOT NULL,
                filename TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'queued',
                progress REAL NOT NULL DEFAULT 0,
                error TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(persona_id) REFERENCES personas(id)
            );

            CREATE TABLE IF NOT EXISTS persona_prompts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                persona_id INTEGER NOT NULL,
                version INTEGER NOT NULL DEFAULT 1,
                content TEXT NOT NULL,
                metadata TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(persona_id) REFERENCES personas(id)
            );
            """
        )


def fetchone(query: str, params: Iterable[Any]) -> Optional[sqlite3.Row]:
    with db_cursor() as cur:
        cur.execute(query, params)
        return cur.fetchone()


def fetchall(query: str, params: Iterable[Any]) -> list[sqlite3.Row]:
    with db_cursor() as cur:
        cur.execute(query, params)
        return cur.fetchall()


def execute(query: str, params: Iterable[Any]) -> int:
    with db_cursor() as cur:
        cur.execute(query, params)
        return cur.lastrowid


def update(query: str, params: Iterable[Any]):
    with db_cursor() as cur:
        cur.execute(query, params)
