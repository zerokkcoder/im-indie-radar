import json
import re
from pathlib import Path

from src.config import OUTPUT, write_file
from src.render import plain
from src.wechat_formatter import convert_md_to_wechat_html

GRADES = {"A": "README 原文", "B": "网页资料", "C": "仅有简介，细节待核实"}
SOCIAL = OUTPUT / "social"


def save_json(path, obj):
    write_file(path, json.dumps(obj, ensure_ascii=False, indent=2) + "\n")


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def report(day, cards, scanned):
    sections = [f"# 🛰️ AI 开源与独立开发情报雷达 ({day})\n\n"
                f"> 今日采集 {scanned} 条，含候补共入选 **{len(cards)}** 个项目。评分和建议供选题参考。"]
    for card in cards:
        c = {k: plain(v) for k, v in card.items() if isinstance(v, str)}
        e = card["eval"]
        sections.append(
            f"### 项目/动态名称：{c['title']}\n\n"
            f"**{card['score']:.2f} / 10** · {e['category']} · {c['source']} · 资料 {c['grade']}（{GRADES[c['grade']]}）\n\n"
            f"- **定位摘要**：{c['summary']}\n"
            f"- **原文摘录**：{c['quote']}\n"
            f"- **工程建议（推演）**：{c['approach']}\n"
            f"- **需求假设**：{c['need']}\n"
            f"- **商业验证建议**：{c['experiment']}\n"
            f"- **预计难度**：{c['difficulty']}\n"
            f"- **原址链接**：<{c['url']}>")
    sections.append("## 产品机会与选题\n\n" + "\n".join(
        f"- **{plain(c['title'])}** · {plain(c['angle'])}  \n  验证方向 · {plain(c['experiment'])}" for c in cards))
    write_file(OUTPUT / f"{day}.md", "\n\n---\n\n".join(sections) + "\n")


def shorten(text, limit):
    return text if len(text) <= limit else text[:limit-1] + "…"


def social(day, cards, editorial):
    titles = [t["title"] for t in editorial["titles"]]
    tips = {row["id"]: row["tip"] for row in editorial["ideas"]}
    n = len(cards)
    intro = f"今天挑了 {n} 个项目。哪些值得动手试？我把来源和自己的验证思路分开写了。"
    wechat = [intro]
    x = [f"1/{n+2} {intro} #AI #独立开发 #开源工具"]
    notes = [f"{titles[0]}\n\n{intro}"]
    jike = ["这次挑了几个值得聊的独立开发问题。"]
    for i, c in enumerate(cards, 1):
        label = GRADES[c["grade"]]
        title, tip = c["title"], tips[c["id"]]
        wechat.append(f"### {i}. {plain(title)}\n\n**{label}** · {plain(c['summary'])}\n\n"
                      f"我的假设是，{plain(c['need'])}\n\n不妨先试试，{plain(tip)}\n\n[查看原文]({c['url']})")
        message = f"{shorten(title, 28)}（{label}）· 验证建议 {tip}"
        x.append(f"{i+1}/{n+2} {shorten(message, 116)} {c['url']}")
        notes.append(f"{i:02d}｜{shorten(title, 32)} · {label}\n待验证 · {shorten(tip, 55)}")
        jike.append(f"· {shorten(title, 24)}（{label}） {shorten(c['angle'], 50)}")
    wechat.append("如果这份笔记对你有用，欢迎关注，后面继续聊独立开发。")
    x.append(f"{n+2}/{n+2} 这些都是待验证的方向。关注我，一起看哪些想法值得做。")
    notes.append("#独立开发 #AI工具 #产品灵感")
    body = "\n\n".join(wechat)
    title_md = "\n".join(f"- {plain(t['title'])}（{plain(t['reason'])}）" for t in editorial["titles"])
    files = {
        "wechat.md": f"### 备选标题\n{title_md}\n\n---\n\n{body}",
        "wechat.html": convert_md_to_wechat_html(body, titles),
        "x_thread.md": "\n\n---\n\n".join(x),
        "xiaohongshu.md": "\n\n".join(notes),
        "jike.md": "\n\n".join(jike),
    }
    for suffix, contents in files.items():
        write_file(SOCIAL / f"{day}_{suffix}", contents + "\n")


def legacy_cards(md):
    cards = []
    for chunk in re.split(r"(?m)^###\s+项目/动态名称[：:]\s*", md)[1:]:
        title, _, content = chunk.partition("\n")
        match = re.search(r"原址链接.*?(https?://[^\s<>\])]+)", content)
        url = match[1] if match else ""
        summary = re.search(r"核心定位\*\*[：:]\s*(.+)", content)
        source = "GitHub" if "github.com/" in url else "Product Hunt" if "producthunt.com/" in url else "其他"
        cards.append(dict(title=title, url=url, summary=summary[1] if summary else "",
                          source=source, grade="历史"))
    return cards
