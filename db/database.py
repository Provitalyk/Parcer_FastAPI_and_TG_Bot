import sqlite3
import os
from contextlib import contextmanager


DB_NAME = "news_bot.db"

def init_db():
    """Создаём таблицы, если их нет"""
    with get_db() as conn:
        # История поисков
        conn.execute("""
            CREATE TABLE IF NOT EXISTS history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                query TEXT NOT NULL,
                source TEXT,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Избранные статьи
        conn.execute("""
                    CREATE TABLE IF NOT EXISTS favorites (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        user_id INTEGER,
                        title TEXT NOT NULL,
                        url TEXT NOT NULL,
                        source TEXT,
                        timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                        UNIQUE(user_id, url)  -- ← Ключевое: делаем пару уникальной
                    )
                """)

        # Настройки пользователей
        conn.execute("""
            CREATE TABLE IF NOT EXISTS settings (
                user_id INTEGER PRIMARY KEY,
                default_source TEXT DEFAULT 'gnews'
            )
        """)

@contextmanager
def get_db():
    """Контекстный менеджер для подключения к БД"""
    conn = sqlite3.connect(DB_NAME, check_same_thread=False)
    conn.row_factory = sqlite3.Row  # чтобы обращаться к колонкам как к dict
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

# === Работа с историей ===
def add_to_history(user_id: int, query: str, source: str):
    with get_db() as conn:
        conn.execute(
            "INSERT INTO history (user_id, query, source) VALUES (?, ?, ?)",
            (user_id, query, source)
        )

def get_history(user_id: int, limit: int = 10) -> list:
    with get_db() as conn:
        cur = conn.execute("""
            SELECT query, source, timestamp FROM history
            WHERE user_id = ?
            ORDER BY timestamp DESC
            LIMIT ?
        """, (user_id, limit))
        return [dict(row) for row in cur.fetchall()]

# === Работа с избранным ===
def add_to_favorites(user_id: int, title: str, url: str, source: str):
    with get_db() as conn:
        conn.execute("""
            INSERT INTO favorites (user_id, title, url, source)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(user_id, url) DO NOTHING
        """, (user_id, title, url, source))

def get_favorites(user_id: int, limit: int = 10) -> list:
    with get_db() as conn:
        cur = conn.execute("""
            SELECT title, url, source, timestamp FROM favorites
            WHERE user_id = ?
            ORDER BY timestamp DESC
            LIMIT ?
        """, (user_id, limit))
        return [dict(row) for row in cur.fetchall()]

def is_favorited(user_id: int, url: str) -> bool:
    with get_db() as conn:
        cur = conn.execute(
            "SELECT 1 FROM favorites WHERE user_id = ? AND url = ?",
            (user_id, url)
        )
        return cur.fetchone() is not None

# === Работа с настройками ===
def set_default_source(user_id: int, source: str):
    with get_db() as conn:
        conn.execute("""
            INSERT INTO settings (user_id, default_source)
            VALUES (?, ?)
            ON CONFLICT(user_id) DO UPDATE SET default_source = ?
        """, (user_id, source, source))

def get_default_source(user_id: int) -> str:
    with get_db() as conn:
        cur = conn.execute(
            "SELECT default_source FROM settings WHERE user_id = ?",
            (user_id,)
        )
        row = cur.fetchone()
        return row["default_source"] if row else "gnews"