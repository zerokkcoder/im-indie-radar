import os
import sqlite3
from datetime import datetime

DB_PATH = os.path.join("data", "radar.db")


def init_db():
    os.makedirs("data", exist_ok=True)
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS processed_items (
                item_id TEXT PRIMARY KEY,
                title TEXT,
                url TEXT,
                score INTEGER,
                created_at TEXT
            )
        """)
        conn.commit()


def is_processed(item_id: str) -> bool:
    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.execute("SELECT 1 FROM processed_items WHERE item_id = ?", (item_id,))
        return cur.fetchone() is not None


def mark_processed(item_id: str, title: str, url: str, score: int):
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            "INSERT OR IGNORE INTO processed_items (item_id, title, url, score, created_at) VALUES (?, ?, ?, ?, ?)",
            (item_id, title, url, score, datetime.utcnow().isoformat()),
        )
        conn.commit()
