"""Persistent candidate queue. Keep the original processed_items history intact."""
import json
import sqlite3
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

DB_PATH = Path("data/radar.db")


def canonical(url):
    parts = urlsplit(url.strip())
    host = parts.netloc.lower().removeprefix("www.")
    path = parts.path.rstrip("/")
    if host == "github.com":
        path = path.lower()
    query = "" if host in {"github.com", "producthunt.com"} else parts.query
    return urlunsplit(("https", host, path, query, "")) if host else ""


def product_id(url, fallback=""):
    return "ph_" + (canonical(url) or fallback)


def connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    with conn:
        conn.executescript("""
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


def ingest(conn, items, day):
    known = set()
    urls = set()
    for old in conn.execute("SELECT item_id,url FROM processed_items"):
        known.add(old["item_id"])
        if old["url"]:
            urls.add(canonical(old["url"]))
        if old["item_id"].startswith("ph_") and old["url"]:
            known.add(product_id(old["url"]))
    queued = {canonical(json.loads(row[0])["url"]): row[1]
              for row in conn.execute("SELECT item,id FROM queue")}
    with conn:
        for item in items:
            url = canonical(item["url"])
            for source in item.get("sources", [item["source"]]):
                conn.execute("""INSERT INTO observations VALUES(?,?,?,?,?,?)
                    ON CONFLICT(day,url,source) DO UPDATE SET stars=coalesce(excluded.stars,stars)""",
                    (day, url, source, item["title"], item.get("stars"), item["description"][:300]))
            if url not in urls and item["id"] not in known and queued.get(url, item["id"]) == item["id"]:
                queued[url] = item["id"]
                conn.execute("""INSERT INTO queue(id,item,state,added) VALUES(?,?,'new',?)
                    ON CONFLICT(id) DO UPDATE SET item=excluded.item""",
                    (item["id"], json.dumps(item, ensure_ascii=False), day))


def candidates(conn, states):
    rows = conn.execute(f"SELECT * FROM queue WHERE state IN ({','.join('?' for _ in states)}) "
                        "ORDER BY attempts,added,id", states)
    for row in rows:
        item = json.loads(row["item"])
        item["attempts"] = row["attempts"]
        if row["evaluation"]:
            item["eval"] = json.loads(row["evaluation"])
        yield item


def scored(conn, item_id, evaluation, accepted):
    with conn:
        conn.execute("UPDATE queue SET state=?,evaluation=? WHERE id=?",
                     ("ready" if accepted else "rejected", json.dumps(evaluation, ensure_ascii=False), item_id))


def retry(conn, item_id):
    with conn:
        conn.execute("UPDATE queue SET state='retry',attempts=attempts+1 WHERE id=?", (item_id,))


def published(conn, cards, day):
    with conn:
        for card in cards:
            conn.execute("INSERT OR IGNORE INTO processed_items VALUES(?,?,?,?,?)",
                         (card["id"], card["title"], card["url"], card["score"], day))
            conn.execute("DELETE FROM queue WHERE id=?", (card["id"],))


def history(conn, day, days=30):
    start = date.fromisoformat(day) - timedelta(days=days)
    return [dict(row) for row in conn.execute(
        "SELECT * FROM observations WHERE day BETWEEN ? AND ? ORDER BY day,url,source",
        (start.isoformat(), day))]


def revisit(conn, day):
    """Revisit featured repos even when they have fallen off Trending."""
    end = date.fromisoformat(day)
    dates = [(end - timedelta(days=n)).isoformat() for n in (1, 7, 30)]
    return [row[0] for row in conn.execute(
        """SELECT DISTINCT url FROM processed_items WHERE item_id LIKE 'gh_%'
           AND substr(created_at,1,10) IN (?,?,?) ORDER BY created_at DESC LIMIT 15""", dates)]
