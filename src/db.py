"""Persistent candidate queue. Keep the original processed_items history intact."""
import json
import sqlite3
from collections.abc import Iterator
from datetime import date, timedelta
from pathlib import Path
from typing import NotRequired, TypedDict, cast
from urllib.parse import urlsplit, urlunsplit

from src.config import MAX_ATTEMPTS, REJECTED_TTL_DAYS

DB_PATH = Path("data/radar.db")


class Item(TypedDict):
    id: str
    url: str
    title: str
    description: str
    source: str
    sources: NotRequired[list[str]]
    stars: NotRequired[int]
    attempts: NotRequired[int]
    eval: NotRequired[dict[str, object]]


class Card(TypedDict):
    id: str
    title: str
    url: str
    score: int


def canonical(url: str) -> str:
    parts = urlsplit(url.strip())
    host = parts.netloc.lower().removeprefix("www.")
    path = parts.path.rstrip("/")
    if host == "github.com":
        path = path.lower()
    query = "" if host in {"github.com", "producthunt.com"} else parts.query
    return urlunsplit(("https", host, path, query, "")) if host else ""


def product_id(url: str, fallback: str = "") -> str:
    return "ph_" + (canonical(url) or fallback)


def connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    with conn:
        _ = conn.executescript("""
        CREATE TABLE IF NOT EXISTS processed_items (
          item_id TEXT PRIMARY KEY, title TEXT, url TEXT, score INTEGER, created_at TEXT
        );
        CREATE TABLE IF NOT EXISTS queue (
          id TEXT PRIMARY KEY, item TEXT NOT NULL, evaluation TEXT,
          state TEXT NOT NULL, added TEXT NOT NULL, attempts INTEGER DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS observations (
          day TEXT, url TEXT, source TEXT, title TEXT, stars INTEGER, description TEXT,
          PRIMARY KEY(day,url,source)
        );
        """)
    return conn


def ingest(conn: sqlite3.Connection, items: list[Item], day: str) -> None:
    # 清理过期的终态记录,避免 rejected 永久滞留、无界增长。
    cutoff = (date.fromisoformat(day) - timedelta(days=REJECTED_TTL_DAYS)).isoformat()
    with conn:
        _ = conn.execute("DELETE FROM queue WHERE state='rejected' AND added < ?", (cutoff,))
    known: set[str] = set()
    urls: set[str] = set()
    for item_id, old_url in cast(Iterator[tuple[str, str]],
                                 conn.execute("SELECT item_id,url FROM processed_items")):
        known.add(item_id)
        if old_url:
            urls.add(canonical(old_url))
        if item_id.startswith("ph_") and old_url:
            known.add(product_id(old_url))
    # 只把活跃状态载入去重表,rejected 已不再占用 URL。
    queued: dict[str, str] = {
        canonical(cast(str, json.loads(item_json)["url"])): item_id
        for item_json, item_id in cast(Iterator[tuple[str, str]],
                                       conn.execute(
                                           "SELECT item,id FROM queue WHERE state IN ('new','ready','retry')"))
    }
    with conn:
        for item in items:
            url = canonical(item["url"])
            for source in item.get("sources", [item["source"]]):
                _ = conn.execute("""INSERT INTO observations VALUES(?,?,?,?,?,?)
                    ON CONFLICT(day,url,source) DO UPDATE SET stars=coalesce(excluded.stars,stars)""",
                    (day, url, source, item["title"], item.get("stars"), item["description"][:300]))
            if url not in urls and item["id"] not in known and queued.get(url, item["id"]) == item["id"]:
                queued[url] = item["id"]
                _ = conn.execute("""INSERT INTO queue(id,item,state,added) VALUES(?,?,'new',?)
                    ON CONFLICT(id) DO UPDATE SET item=excluded.item""",
                    (item["id"], json.dumps(item, ensure_ascii=False), day))


def candidates(conn: sqlite3.Connection, states: list[str]) -> Iterator[Item]:
    query = ("SELECT item,attempts,evaluation FROM queue WHERE state IN (" +
             ",".join("?" for _ in states) + ") ORDER BY attempts,added,id")
    rows = cast(Iterator[tuple[str, int, str | None]], conn.execute(query, states))
    for item_json, attempts, evaluation_json in rows:
        item = cast(Item, json.loads(item_json))
        item["attempts"] = attempts
        if evaluation_json:
            item["eval"] = cast(dict[str, object], json.loads(evaluation_json))
        yield item


def scored(conn: sqlite3.Connection, item_id: str, evaluation: dict[str, object], accepted: bool) -> None:
    with conn:
        _ = conn.execute("UPDATE queue SET state=?,evaluation=? WHERE id=?",
                         ("ready" if accepted else "rejected", json.dumps(evaluation, ensure_ascii=False), item_id))


def retry(conn: sqlite3.Connection, item_id: str) -> None:
    # 达到上限后转入终态 rejected,不再每天重抓。
    with conn:
        _ = conn.execute(
            "UPDATE queue SET state=CASE WHEN attempts+1 >= ? THEN 'rejected' ELSE 'retry' END,"
            + " attempts=attempts+1 WHERE id=?",
            (MAX_ATTEMPTS, item_id))


def published(conn: sqlite3.Connection, cards: list[Card], day: str) -> None:
    with conn:
        for card in cards:
            _ = conn.execute("INSERT OR IGNORE INTO processed_items VALUES(?,?,?,?,?)",
                             (card["id"], card["title"], card["url"], card["score"], day))
            _ = conn.execute("DELETE FROM queue WHERE id=?", (card["id"],))


def history(conn: sqlite3.Connection, day: str, days: int = 30) -> list[dict[str, object]]:
    start = date.fromisoformat(day) - timedelta(days=days)
    rows = cast(Iterator[dict[str, object]], conn.execute(
        "SELECT * FROM observations WHERE day BETWEEN ? AND ? ORDER BY day,url,source",
        (start.isoformat(), day)))
    return [dict(row) for row in rows]


def revisit(conn: sqlite3.Connection, day: str) -> list[str]:
    """Revisit featured repos even when they have fallen off Trending."""
    end = date.fromisoformat(day)
    dates = [(end - timedelta(days=n)).isoformat() for n in (1, 7, 30)]
    rows = cast(Iterator[tuple[str]], conn.execute(
        """SELECT DISTINCT url FROM processed_items WHERE item_id LIKE 'gh_%'
           AND substr(created_at,1,10) IN (?,?,?) ORDER BY created_at DESC LIMIT 15""", dates))
    return [url for (url,) in rows]
