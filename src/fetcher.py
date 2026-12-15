import httpx
from bs4 import BeautifulSoup

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
}

HN_HOST = "hacker-news" + "." + "firebaseio" + "." + "com"
HN_WEB = "news" + "." + "ycombinator" + "." + "com"
GH_HOST = "github" + "." + "com"


def fetch_hn_top_ai_stories(limit: int = 30) -> list[dict]:
    """抓取 Hacker News 热门帖并关键词初筛"""
    keywords = ("ai", "llm", "agent", "mcp", "open source", "indie", "saas", "gpt", "claude", "rag", "workflow")
    results = []
    api_base = f"https://{HN_HOST}/v0"
    try:
        with httpx.Client(timeout=10.0, headers=HEADERS) as client:
            top_ids = client.get(f"{api_base}/topstories.json").json()[:limit]
            for item_id in top_ids:
                item = client.get(f"{api_base}/item/{item_id}.json").json()
                if not item or "title" not in item:
                    continue
                title_lower = item["title"].lower()
                if any(k in title_lower for k in keywords):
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


def fetch_github_trending() -> list[dict]:
    """抓取 GitHub 每日 Trending 榜单并筛选 AI/独立开发相关项目"""
    keywords = ("ai", "llm", "agent", "mcp", "rag", "gpt", "claude", "model", "automation", "crawler", "bot")
    results = []
    try:
        with httpx.Client(timeout=10.0, headers=HEADERS) as client:
            resp = client.get(f"https://{GH_HOST}/trending?since=daily")
            soup = BeautifulSoup(resp.text, "html.parser")
            for article in soup.select("article.Box-row"):
                h2 = article.select_one("h2 a")
                if not h2:
                    continue
                repo_path = h2["href"].strip("/")
                desc_tag = article.select_one("p")
                desc = desc_tag.get_text(strip=True) if desc_tag else ""
                combined = f"{repo_path} {desc}".lower()
                if any(k in combined for k in keywords):
                    results.append({
                        "id": f"gh_{repo_path}",
                        "source": "GitHub Trending",
                        "title": repo_path,
                        "url": f"https://{GH_HOST}/{repo_path}",
                        "description": desc,
                    })
    except Exception as e:
        print(f"[Warn] GitHub Trending 抓取异常: {e}")
    return results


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