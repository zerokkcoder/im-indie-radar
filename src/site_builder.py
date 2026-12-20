import json
import re
from pathlib import Path

from src.config import OUTPUT, repository, write_file
from src.render import render_md, safe_link
from src.reports import SOCIAL, legacy_cards, read_json
from src.trends import archive_trends

WEB = Path(__file__).resolve().parent / "web"


def archive(path, inline):
    day = path.stem
    raw = path.read_text(encoding="utf-8")
    fragment = render_md(raw, strip_heading=True)
    frag = OUTPUT / "fragments" / f"{day}.html"
    write_file(frag, fragment)
    sidecar = OUTPUT / "cards" / f"{day}.json"
    try:
        data = read_json(sidecar) if sidecar.exists() else {"cards": legacy_cards(raw)}
    except (OSError, ValueError):
        print(f"[首页跳过] {day} 卡片 JSON 损坏，改用正文推导")
        data = {"cards": legacy_cards(raw)}
    parts = re.split(r"(?m)^###\s+项目/动态名称[：:]", raw)[1:]
    for i, card in enumerate(data["cards"]):
        card["search"] = parts[i] if i < len(parts) else raw
        if not safe_link(card["url"]):
            card["url"] = ""
        card["category"] = card.get("eval", {}).get("category", "历史简报")
    files = {key: (SOCIAL / f"{day}_{suffix}").as_posix() for key, suffix in
             [("公众号工作台", "wechat.html"), ("X 推文", "x_thread.md"),
              ("小红书", "xiaohongshu.md"), ("即刻", "jike.md")]
             if (SOCIAL / f"{day}_{suffix}").exists()}
    return dict(date=day, cards=data["cards"], files=files, frag=frag.as_posix(),
                editorial=data.get("editorial", {}), html=fragment if inline else "")


def build_site_index():
    paths = sorted(OUTPUT.glob("20??-??-??.md"), reverse=True)
    issues = [archive(path, i < 7) for i, path in enumerate(paths)]
    trend_file = OUTPUT / "trends.json"
    weeks = sorted((OUTPUT / "weekly").glob("20??-??-??.md"), reverse=True)
    try:
        stats = read_json(trend_file) if trend_file.exists() else {}
    except (OSError, ValueError):
        print("[首页跳过] trends.json 读取失败，改用简报数据推导趋势")
        stats = {}
    if issues and not stats:
        stats = archive_trends(issues[0]["date"], [
            dict(card, date=issue["date"]) for issue in issues for card in issue["cards"]])
    data = dict(issues=issues, trends=stats,
                weeks=[dict(day=p.stem, html=render_md(p.read_text(encoding="utf-8"))) for p in weeks])
    page = (WEB / "index.html").read_text(encoding="utf-8")
    page = page.replace("__CSS__", (WEB / "style.css").read_text(encoding="utf-8"))
    page = page.replace("__JS__", (WEB / "app.js").read_text(encoding="utf-8"))
    page = page.replace("__REPO__", repository())
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c")
    write_file("index.html", page.replace("__DATA__", payload))
    print(f"站点已更新 · {len(issues)} 期 · {sum(len(i['cards']) for i in issues)} 张项目卡")
