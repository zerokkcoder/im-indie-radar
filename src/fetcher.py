import httpx


def fetch_hn_top_ai_stories(limit: int = 30) -> list[dict]:
    """抓取 Hacker News 热门帖并初步关键词初筛"""
    keywords = ("ai", "llm", "agent", "mcp", "open source", "indie", "saas", "gpt", "claude", "rag")
    results = []
    with httpx.Client(timeout=15.0) as client:
        top_ids = client.get("https://firebaseio.com").json()[:limit]
        for item_id in top_ids:
            item = client.get(f"https://firebaseio.com{item_id}.json").json()
            if not item or "title" not in item:
                continue
            title_lower = item["title"].lower()
            if any(k in title_lower for k in keywords):
                results.append({
                    "id": f"hn_{item_id}",
                    "title": item["title"],
                    "url": item.get("url", f"https://ycombinator.com{item_id}"),
                    "description": item.get("text", "")[:1000],
                    "score": item.get("score", 0),
                })
    return results
