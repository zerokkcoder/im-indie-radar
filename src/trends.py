import re
from collections import Counter, defaultdict
from datetime import date, timedelta

from src.config import OUTPUT, write_file
from src.reports import legacy_cards, read_json
from src.render import plain

TOPICS = ("MCP", "RAG", "Agent", "LLM", "SaaS", "Claude", "Automation", "Workflow", "Crawler")


def trends(rows, day):
    end = date.fromisoformat(day)
    week = (end - timedelta(days=6)).isoformat()
    topics = defaultdict(set)
    sources = defaultdict(set)
    stars = defaultdict(dict)
    names = {}
    demands = {}
    for row in rows:
        key = row["url"]
        names[key] = row["title"]
        if row["stars"] is not None:
            stars[key][row["day"]] = row["stars"]
        if row["day"] < week or row["source"] == "Star 回访":
            continue
        sources[key].add(row["source"])
        content = row["title"] + " " + row["description"]
        for topic in TOPICS:
            if re.search(rf"(?<![a-z0-9]){topic}s?(?![a-z0-9])", content, re.I):
                topics[topic].add(key)
        if row["source"] == "GitHub Issues" or re.search(
                r"ask hn:|looking for|i need|feature request|is there a", row["title"], re.I):
            demands[key] = row["title"]
    growth = []
    for url, samples in stars.items():
        if day not in samples:
            continue
        changes = {}
        for days in (1, 7, 30):
            previous = (end - timedelta(days=days)).isoformat()
            if previous in samples:
                changes[str(days)] = samples[day] - samples[previous]
        if changes:
            growth.append(dict(title=names[url], url=url, changes=changes))
    return {
        "day": day,
        "topics": dict(Counter({k: len(v) for k, v in topics.items()}).most_common()),
        "growth": growth,
        "multi": [dict(title=names[url], url=url, sources=sorted(labels))
                  for url, labels in sources.items() if len(labels) > 1],
        "demands": [dict(title=title, url=url) for url, title in list(demands.items())[-20:][::-1]],
    }


def archive_trends(day, cards):
    """Archived reports have titles and summaries, but no historical star counts."""
    rows = [dict(day=c.get("date", day), title=c["title"], url=c["url"] or c["title"],
                 description=c["summary"], source=c["source"], stars=None) for c in cards]
    return dict(trends(rows, day), archive=True)


def weekly(day, stats):
    end = date.fromisoformat(day)
    start = (end - timedelta(days=6)).isoformat()
    projects = {}
    issues = 0
    for path in sorted(OUTPUT.glob("20??-??-??.md"), reverse=True):
        if not start <= path.stem <= day:
            continue
        issues += 1
        data = OUTPUT / "cards" / f"{path.stem}.json"
        cards = read_json(data)["cards"] if data.exists() else legacy_cards(path.read_text(encoding="utf-8"))
        for card in cards:
            projects.setdefault(card["url"] or card["title"], card)
    if not projects:
        return
    if not stats:
        stats = archive_trends(day, projects.values())
    sample = "入选项目" if stats.get("archive") else "采集候选"
    lines = [f"# 独立开发周报 · {start} 至 {day}", f"收录 {issues} 期，去重后 {len(projects)} 个项目。",
             f"## 七日热词（{sample}，按网址去重）",
             " · ".join(f"{k} {v}" for k, v in stats.get("topics", {}).items()) or "暂无同期采集记录。",
             "## 本周精选"]
    for c in sorted(projects.values(), key=lambda c: c.get("score", 0), reverse=True)[:10]:
        lines.append(f"### [{plain(c['title'])}]({c['url']}) · 资料 {c['grade']}\n\n{plain(c['summary'])}")
        if c.get("experiment"):
            lines.append(f"验证建议 · {plain(c['experiment'])}")
    if stats.get("demands"):
        lines += ["## 需求线索"] + [f"- [{plain(r['title'])}]({r['url']})" for r in stats["demands"][:5]]
    write_file(OUTPUT / "weekly" / f"{day}.md", "\n\n".join(lines) + "\n")
