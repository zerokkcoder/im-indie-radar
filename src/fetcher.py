import re
import feedparser
import httpx
from bs4 import BeautifulSoup

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
}

HN_HOST = "hacker-news" + "." + "firebaseio" + "." + "com"
HN_WEB = "news" + "." + "ycombinator" + "." + "com"
GH_HOST = "github" + "." + "com"
PH_HOST = "www" + "." + "producthunt" + "." + "com"

# 预编译单词边界正则，避免 Hawaiian 等词被误匹配
AI_INDIE_PATTERN = re.compile(
    r"\b(ai|llm|agent|mcp|open[- ]source|indie|saas|gpt|claude|rag|workflow|model|automation|crawler|bot)\b",
    re.I,
)

def fetch_hn_top_ai_stories(limit: int = 35) -> list[dict]:
    """1. 抓取 Hacker News 热门帖并正则精准初筛"""
    results = []
    api_base = f"https://{HN_HOST}/v0"
    try:
        with httpx.Client(timeout=10.0, headers=HEADERS) as client:
            top_ids = client.get(f"{api_base}/topstories.json").json()[:limit]
            for item_id in top_ids:
                item = client.get(f"{api_base}/item/{item_id}.json").json()
                if not item or "title" not in item:
                    continue
                if AI_INDIE_PATTERN.search(item["title"]):
                    results.append({
                        "id": f"hn_{item_id}",
                        "source": "Hacker News",
                        "title": item["title"],
                        "url": item.get("url", f"https://{HN_WEB}/item?id={item_id}"),
                        "description": item.get("text", "")[:1000],
                    })
    except Exception as e:
        print(f"[Warn] Hacker News 抓取异常: {e}")
    return results

def fetch_github_trending(since: str = "daily") -> list[dict]:
    """2. 抓取 GitHub Trending（支持 daily 日榜与 weekly 周榜）"""
    results = []
    source_label = "GitHub Trending (日榜)" if since == "daily" else "GitHub Trending (周榜)"
    try:
        with httpx.Client(timeout=10.0, headers=HEADERS) as client:
            resp = client.get(f"https://{GH_HOST}/trending?since={since}")
            soup = BeautifulSoup(resp.text, "html.parser")
            for article in soup.select("article.Box-row"):
                h2 = article.select_one("h2 a")
                if not h2:
                    continue
                repo_path = h2["href"].strip("/")
                desc_tag = article.select_one("p")
                desc = desc_tag.get_text(strip=True) if desc_tag else ""
                if AI_INDIE_PATTERN.search(f"{repo_path} {desc}"):
                    results.append({
                        # 日榜和周榜统一使用 gh_{repo_path} 作为 ID，天然去重
                        "id": f"gh_{repo_path}",
                        "source": source_label,
                        "title": repo_path,
                        "url": f"https://{GH_HOST}/{repo_path}",
                        "description": desc,
                    })
    except Exception as e:
        print(f"[Warn] {source_label} 抓取异常: {e}")
    return results

def fetch_product_hunt_ai(limit: int = 25) -> list[dict]:
    """3. 通过官方 RSS 抓取 Product Hunt 最新 AI / 独立开发新品"""
    results = []
    feed_url = f"https://{PH_HOST}/feed"
    try:
        with httpx.Client(timeout=10.0, headers=HEADERS, follow_redirects=True) as client:
            resp = client.get(feed_url)
            feed = feedparser.parse(resp.text)
            for entry in feed.entries[:limit]:
                title = entry.get("title", "").strip()
                summary_raw = entry.get("summary", "")
                summary_clean = BeautifulSoup(summary_raw, "html.parser").get_text(" ", strip=True)
                link = entry.get("link", "")
                item_uid = entry.get("id", link or title)

                if AI_INDIE_PATTERN.search(f"{title} {summary_clean}"):
                    results.append({
                        "id": f"ph_{abs(hash(item_uid))}",
                        "source": "Product Hunt",
                        "title": title,
                        "url": link,
                        "description": summary_clean[:800],
                    })
    except Exception as e:
        print(f"[Warn] Product Hunt 抓取异常: {e}")
    return results

def fetch_all_sources() -> list[dict]:
    """聚合四大情报源并做内存级 ID 去重"""
    raw = (
        fetch_github_trending(since="daily")
        + fetch_github_trending(since="weekly")
        + fetch_product_hunt_ai(limit=25)
        + fetch_hn_top_ai_stories(limit=35)
    )
    seen = set()
    unique_items = []
    for item in raw:
        if item["id"] not in seen:
            seen.add(item["id"])
            unique_items.append(item)
    return unique_items

def fetch_page_context(url: str) -> str:
    """抓取目标链接纯文本内容（用于给 Agent B 提供深度分析素材）"""
    try:
        with httpx.Client(timeout=10.0, headers=HEADERS, follow_redirects=True) as client:
            resp = client.get(url)
            soup = BeautifulSoup(resp.text, "html.parser")
            for tag in soup(["script", "style", "nav", "footer", "header"]):
                tag.decompose()
            text = " ".join(soup.stripped_strings)
            return text[:6000]
    except Exception as e:
        return f"正文抓取失败({e})，请结合标题与简介进行分析。"