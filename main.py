import argparse
import os
from pathlib import Path
from contextlib import closing
from datetime import date

from src import db
from src.agents import evaluate_items_batch, generate_social_posts
from src.config import OUTPUT, today
from src.fetcher import fetch_all_sources
from src.ranking import eligible, select
from src.reports import SOCIAL, read_json, report, save_json, social
from src.rss_builder import build_rss_feed
from src.site_builder import build_site_index
from src.trends import trends, weekly


def collect(conn, day):
    items = fetch_all_sources(db.revisit(conn, day))
    db.ingest(conn, items, day)
    stats = trends(db.history(conn, day), day)
    save_json(OUTPUT / "trends.json", stats)
    fresh = list(db.candidates(conn, ["new"]))
    for start in range(0, len(fresh), 40):
        batch = fresh[start:start+40]
        results = evaluate_items_batch(batch)
        for item in batch:
            evaluation = results.get(item["id"])
            if evaluation:
                db.scored(conn, item["id"], evaluation, eligible(evaluation))
        if len(results) < len(batch):
            print(f"[待补评] {len(batch) - len(results)} 条")
        if not results:
            raise RuntimeError("评分结果无效，已保留候选")
    pool = list(db.candidates(conn, ["ready", "retry"]))
    cards = select(conn, pool)
    if not cards:
        print("未产生有效卡片，保留候补，不发布空简报。")
        return None
    return {"day": day, "scanned": sum(not i.get("snapshot") for i in items), "cards": cards}


def edition(conn, day):
    path = OUTPUT / "cards" / f"{day}.json"
    if path.exists():
        data = read_json(path)
    elif (OUTPUT / f"{day}.md").exists():
        print(f"{day} 已有历史简报，保留原稿。")
        return False
    else:
        data = collect(conn, day)
        if not data:
            return False
        save_json(path, data)
    cards = data["cards"]
    report(day, cards, data["scanned"])
    db.published(conn, cards, day)
    new = "editorial" not in data
    if new:
        data["editorial"] = generate_social_posts(cards)
    social(day, cards, data["editorial"])
    if new:
        save_json(path, data)
    return new


def build(day, force_weekly=False):
    if force_weekly or date.fromisoformat(day).weekday() == 6:
        path = OUTPUT / "trends.json"
        stats = read_json(path) if path.exists() else {}
        weekly(day, stats if stats.get("day") == day else {})
    build_site_index()
    build_rss_feed()


def queue_notification(day):
    """A complete edition can predate the notification marker or the JSON card format."""
    marker = Path("data/notification.json")
    pending = read_json(marker) if marker.exists() else {}
    ready = (OUTPUT / f"{day}.md").is_file() and all(
        (SOCIAL / f"{day}_{suffix}").is_file()
        for suffix in ("wechat.md", "wechat.html", "x_thread.md")
    )
    if ready and pending.get("day") != day:
        pending = {"day": day, "sent": False}
        save_json(marker, pending)
    if pending and not pending["sent"]:
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as out:
            print(f"edition={pending['day']}", file=out)
        print(f"[飞书] {pending['day']} 待部署后推送")
    elif ready:
        print(f"[飞书] {day} 已发送，跳过重复推送")
    else:
        print(f"[飞书] {day} 没有完整的分发稿，跳过推送")


def run(day=None):
    day = day or today()
    new = False
    try:
        with closing(db.connect()) as conn:
            for path in sorted((OUTPUT / "cards").glob("20??-??-??.json")):
                if path.stem < day and "editorial" not in read_json(path):
                    try:
                        edition(conn, path.stem)
                    except Exception as exc:
                        print(f"[旧稿待补] {path.stem} {type(exc).__name__}")
            new = edition(conn, day)
    finally:
        build(day)
    if os.getenv("GITHUB_OUTPUT"):
        queue_notification(day)
    return new


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--build", action="store_true", help="只重建静态首页与 RSS")
    parser.add_argument("--weekly", action="store_true", help="从已存简报生成近七天周报")
    args = parser.parse_args()
    if args.build or args.weekly:
        build(today(), args.weekly)
    else:
        run()
