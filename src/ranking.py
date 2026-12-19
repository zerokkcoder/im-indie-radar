from collections import Counter

from src.config import MIN_SCORE, TOP_N, options
from src.db import retry
from src.fetcher import fetch_page_context
from src.agents import generate_deep_dive

WEIGHTS = dict(business=25, innovation=20, feasibility=20, reach=15, demand=10)
TRUST = dict(A=10, B=8, C=5, D=0)


def score(evaluation, grade):
    points = sum(evaluation[k] * weight for k, weight in WEIGHTS.items())
    return (points + 10 * TRUST[grade]) / 100


def eligible(evaluation):
    return evaluation["worth"] and score(evaluation, "A") >= MIN_SCORE


def select(conn, pool):
    """First prefer distinct sources, then fill remaining slots with backups."""
    interests = [s.casefold() for s in options("RADAR_INTERESTS")]
    counts = Counter()
    cards = []

    def priority(item):
        evaluation = item["eval"]
        fields = [item["title"], evaluation["category"], evaluation["topic"], item["description"]]
        match = any(term in " ".join(fields).casefold() for term in interests)
        return (-counts[item["source"]], score(evaluation, "A") + 0.5 * match - item.get("attempts", 0))

    failures = 0
    for _ in range(min(len(pool), TOP_N * 3)):
        item = max(pool, key=priority)
        pool.remove(item)
        grade, text = fetch_page_context(item)
        value = score(item["eval"], grade)
        if grade == "D" or value < MIN_SCORE:
            retry(conn, item["id"])
            continue
        try:
            analysis = generate_deep_dive(item, grade, text)
        except Exception as exc:
            print(f"[待重试] {item['title']} {type(exc).__name__}")
            retry(conn, item["id"])
            failures += 1
            if getattr(exc, "status_code", None) in (400, 401, 403, 404):
                raise
            if failures >= 3:
                break
            continue
        failures = 0
        card = {k: item[k] for k in ("id", "title", "url", "source", "eval")}
        if grade == "C":
            # No article was available. Only the actual feed excerpt may describe the product.
            analysis["summary"] = analysis["quote"]
            analysis["approach"] = "先查阅官方文档，核实功能边界和实现条件。"
        cards.append(dict(card, grade=grade, score=value, **analysis))
        counts[item["source"]] += 1
        if len(cards) == TOP_N:
            break
    if not cards and failures:
        raise RuntimeError("拆解未成功，候选已保留")
    return sorted(cards, key=lambda card: card["score"], reverse=True)
