import json
import re
from collections import Counter
from pathlib import Path

from src.config import OUTPUT, write_file
from src.render import plain
from src.wechat_formatter import article_from_report, convert_md_to_wechat_html

GRADES = {"A": "README 原文", "B": "网页资料", "C": "仅有简介，细节待核实", "历史": "历史简报"}
SOCIAL = OUTPUT / "social"
SIGNAL_LABELS = {"stars": "Star", "forks": "Fork", "open_issues": "开放 issue/PR",
                 "commits_7d": "7日提交", "pushed_at": "最近推送", "commits_sampled": "采样提交"}
ANALYSIS_KEYS = ("quote", "summary", "headline", "angle", "approach", "need",
                 "experiment", "difficulty", "observation")


def save_json(path, obj):
    write_file(path, json.dumps(obj, ensure_ascii=False, indent=2) + "\n")


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def analysis_of(card):
    """Accept the new tiered cards and the old flat JSON sidecars."""
    nested = card.get("analysis")
    if isinstance(nested, dict):
        return nested
    return {key: card[key] for key in ANALYSIS_KEYS if key in card}


def text_of(card, analysis, *keys):
    for key in keys:
        value = analysis.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return ""


def signal_text(card):
    signals = card.get("signals")
    if not isinstance(signals, dict):
        return ""
    parts = [f"{SIGNAL_LABELS[key]} {signals[key]}" for key in SIGNAL_LABELS
             if key in signals and signals[key] is not None]
    return " · ".join(parts)


def report(day, cards, scanned):
    counts = Counter(card.get("grade", "历史") for card in cards)
    lead = (f"采集 {scanned} 条，入选 {len(cards)} 条"
            f"（A {counts.get('A', 0)} / B {counts.get('B', 0)} / C {counts.get('C', 0)}）。"
            "来源与推演分开标注，没有实测的部分不当结论。")
    sections = [f"# 🛰️ AI 开源与独立开发情报雷达 ({day})\n\n> {lead}"]
    for card in cards:
        analysis = analysis_of(card)
        grade = card.get("grade", "历史")
        label = GRADES.get(grade, grade)
        lines = [
            f"### 项目/动态名称：{plain(card['title'])}",
            "",
            f"**{card['score']:.2f} / 10** · {card['eval']['category']} · "
            f"{plain(card['source'])} · 资料 {grade}（{label}）",
            "",
            f"- **定位摘要**：{plain(text_of(card, analysis, 'summary'))}",
            f"- **原文摘录**：{plain(text_of(card, analysis, 'quote'))}",
        ]
        signals = signal_text(card)
        if signals:
            lines.append(f"- **来源信号**：{plain(signals)}")
        if grade == "A":
            for name, key in (("工程线索（据原文）", "approach"), ("需求线索", "need"),
                              ("验证动作", "experiment"), ("预计难度", "difficulty")):
                if key in analysis:
                    lines.append(f"- **{name}**：{plain(text_of(card, analysis, key))}")
        elif grade == "B" and "observation" in analysis:
            lines.append(f"- **网页观察**：{plain(text_of(card, analysis, 'observation'))}")
        angle = text_of(card, analysis, "angle")
        if angle:
            lines.append(f"- **选题问题**：{plain(angle)}")
        lines.append(f"- **原址链接**：<{card['url']}>")
        sections.append("\n".join(lines))

    opportunities = []
    for card in cards:
        analysis = analysis_of(card)
        headline = text_of(card, analysis, "headline") or card["title"]
        angle = text_of(card, analysis, "angle", "summary")
        experiment = text_of(card, analysis, "experiment")
        line = f"- **{plain(headline)}** — {plain(angle)}"
        if experiment:
            line += f"\n  验证 · {plain(experiment)}"
        opportunities.append(line)
    sections.append("## 产品机会与选题\n\n" + "\n".join(opportunities))
    write_file(OUTPUT / f"{day}.md", "\n\n---\n\n".join(sections) + "\n")


def shorten(text, limit):
    return text if len(text) <= limit else text[:limit-1] + "…"


def build_editorial(day, cards):
    """Headlines and actions come from the validated one-pass analysis, not a second model call."""
    titles = []
    seen = set()
    for card in cards:
        analysis = analysis_of(card)
        reason = text_of(card, analysis, "angle", "summary")
        for candidate in (analysis.get("headline"), card["title"], analysis.get("summary")):
            if not isinstance(candidate, str) or not candidate.strip():
                continue
            title = shorten(candidate.strip(), 22)
            if title in seen:
                continue
            seen.add(title)
            titles.append({"title": title, "reason": f"{GRADES.get(card.get('grade'), '历史')}：{reason}"})
            break
        if len(titles) >= 3:
            break
    ideas = []
    for card in cards:
        analysis = analysis_of(card)
        tip = text_of(card, analysis, "experiment", "angle", "summary")
        ideas.append({"id": card["id"], "tip": shorten(tip, 60)})
    return {"titles": titles, "ideas": ideas}


def write_wechat(day, title_md, titles):
    source = (OUTPUT / f"{day}.md").read_text(encoding="utf-8")
    body = article_from_report(source)
    page = convert_md_to_wechat_html(body, titles)
    write_file(SOCIAL / f"{day}_wechat.md", f"### 备选标题\n{title_md}\n\n---\n\n{body}\n")
    write_file(SOCIAL / f"{day}_wechat.html", page + "\n")


def social(day, cards, editorial):
    titles = [t["title"] for t in editorial["titles"]]
    tips = {row["id"]: row["tip"] for row in editorial["ideas"]}
    counts = Counter(card.get("grade", "历史") for card in cards)
    n = len(cards)
    lead = (f"本期 {n} 条：A {counts.get('A', 0)} / B {counts.get('B', 0)} / "
            f"C {counts.get('C', 0)}。下面只列来源能支持的部分。")
    x = [f"1/{n+1} {lead} #AI #独立开发 #开源工具"]
    notes = [f"{titles[0]}\n\n{lead}"]
    jike = [f"本期 {n} 条线索，按资料等级列。"]
    for i, card in enumerate(cards, 1):
        analysis = analysis_of(card)
        grade = card.get("grade", "历史")
        label = GRADES.get(grade, grade)
        headline = text_of(card, analysis, "headline") or card["title"]
        angle = text_of(card, analysis, "angle", "summary")
        tip = tips.get(card["id"], "")
        detail = angle if angle else tip
        x.append(f"{i+1}/{n+1} {shorten(f'{headline}（{label}）· {detail}', 116)} {card['url']}")
        notes.append(f"{i:02d}｜{shorten(headline, 32)}（{label}）\n{detail}\n来源：{card['url']}")
        jike.append(f"· {shorten(headline, 24)}（{label}）：{shorten(detail, 50)}")
    notes.append("#独立开发 #AI工具 #产品线索")
    title_md = "\n".join(f"- {plain(t['title'])}（{plain(t['reason'])}）" for t in editorial["titles"])
    write_wechat(day, title_md, titles)
    files = {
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
