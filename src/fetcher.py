import os
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit

import feedparser
import httpx
from bs4 import BeautifulSoup

from src.config import WORKERS, options
from src.db import canonical, product_id

HEADERS = {"User-Agent": "IM-Indie-Radar/2.0 (+https://github.com/zerokkcoder/im-indie-radar)"}
INTEREST = re.compile(
    r"\b(ai|llms?|agents?|mcp|open[- ]source|indie|saas|gpt|claude|rag|workflows?|models?|automation|crawler|bots?)\b",
    re.I,
)


def get(client, url):
    return client.get(url).raise_for_status()


def request_headers():
    headers = HEADERS.copy()
    token = os.getenv("GITHUB_TOKEN", "").strip()
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def _commit_time(row: dict[str, object]) -> datetime | None:
    commit = row.get("commit")
    author = commit.get("author") if isinstance(commit, dict) else None
    raw = author.get("date") if isinstance(author, dict) else None
    if not isinstance(raw, str):
        return None
    try:
        return datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None


def repo_signals(client, url: str) -> dict[str, object]:
    """Read only facts GitHub actually reports; an API failure means no signals."""
    parts = urlsplit(url)
    name = parts.path.strip("/")
    if parts.hostname != "github.com" or not re.fullmatch(r"[\w.-]+/[\w.-]+", name):
        return {}
    base = f"https://api.github.com/repos/{name}"
    try:
        repo = get(client, base).json()
        commits = get(client, f"{base}/commits?per_page=100").json()
    except (ValueError, httpx.HTTPError):
        return {}
    if not isinstance(repo, dict) or not isinstance(commits, list):
        return {}
    cutoff = datetime.now(timezone.utc) - timedelta(days=7)
    recent = [row for row in commits if (when := _commit_time(row)) is not None and when >= cutoff]
    return dict(stars=repo.get("stargazers_count"), forks=repo.get("forks_count"),
                open_issues=repo.get("open_issues_count"), pushed_at=repo.get("pushed_at"),
                commits_7d=len(recent), commits_sampled=len(commits))


def hn(client):
    base = "https://hacker-news.firebaseio.com/v0"
    ids = {}
    for feed, limit in [("topstories", 35), ("showstories", 12), ("askstories", 12)]:
        try:
            ids.update(dict.fromkeys(get(client, f"{base}/{feed}.json").json()[:limit]))
        except (ValueError, httpx.HTTPError) as exc:
            print(f"[HN] {feed} {type(exc).__name__}")

    def story(uid):
        try:
            row = get(client, f"{base}/item/{uid}.json").json() or {}
            title = row.get("title", "")
            if INTEREST.search(title):
                return dict(id=f"hn_{uid}", source="Hacker News", title=title,
                            url=row.get("url") or f"https://news.ycombinator.com/item?id={uid}",
                            description=BeautifulSoup(row.get("text") or "", "html.parser").get_text(" ")[:1000])
        except (ValueError, httpx.HTTPError) as exc:
            print(f"[HN] {uid} {type(exc).__name__}")

    with ThreadPoolExecutor(WORKERS) as pool:
        return list(filter(None, pool.map(story, ids)))


def github(client, since):
    page = get(client, f"https://github.com/trending?since={since}")
    result = []
    for row in BeautifulSoup(page.text, "html.parser").select("article.Box-row"):
        anchor = row.select_one("h2 a[href]")
        if not anchor:
            continue
        name = anchor["href"].strip("/")
        desc = row.p.get_text(" ", strip=True) if row.p else ""
        stars = row.select_one('a[href$="/stargazers"]')
        count = stars.get_text(strip=True).replace(",", "") if stars else ""
        if INTEREST.search(f"{name} {desc}"):
            result.append(dict(id="gh_" + name, title=name, url=f"https://github.com/{name}",
                               source="GitHub Trending", description=desc,
                               stars=int(count) if count.isdigit() else None))
    return result


def product_hunt(client):
    feed = feedparser.parse(get(client, "https://www.producthunt.com/feed").content)
    result = []
    for entry in feed.entries[:25]:
        title = entry.get("title", "").strip()
        text = BeautifulSoup(entry.get("summary", ""), "html.parser").get_text(" ", strip=True)
        link = entry.get("link", "")
        if link and INTEREST.search(f"{title} {text}"):
            result.append(dict(id=product_id(link), source="Product Hunt", title=title,
                               url=link, description=text[:800]))
    return result


def issues(client, repo):
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", repo):
        raise ValueError("RADAR_ISSUES 需要 owner/repo")
    rows = get(client, f"https://api.github.com/repos/{repo}/issues?state=open&per_page=10").json()
    return [dict(id=f"issue_{row['id']}", source="GitHub Issues", title=f"{repo} · {row['title']}",
                 description=(row.get("body") or "")[:600], url=row["html_url"])
            for row in rows if "pull_request" not in row]


def star_snapshot(client, url):
    parts = urlsplit(url)
    name = parts.path.strip("/")
    if parts.hostname != "github.com" or not re.fullmatch(r"[\w.-]+/[\w.-]+", name):
        return []
    repo = get(client, f"https://api.github.com/repos/{name}").json()
    return [dict(id="gh_" + name, title=name, url=url, source="Star 回访",
                 description=repo.get("description") or "", stars=repo["stargazers_count"],
                 snapshot=True)]


def fetch_all_sources(watch=()):
    jobs = [("GitHub 日榜", github, "daily"), ("GitHub 周榜", github, "weekly"),
            ("Product Hunt", product_hunt), ("HN", hn)]
    jobs.extend((repo, issues, repo) for repo in options("RADAR_ISSUES")[:5])
    jobs.extend(("Star 回访", star_snapshot, url) for url in watch)
    unique = {}
    with httpx.Client(timeout=10, headers=request_headers(), follow_redirects=True) as client, \
            ThreadPoolExecutor(WORKERS) as pool:
        futures = [(name, pool.submit(func, client, *args)) for name, func, *args in jobs]
        for name, future in futures:
            try:
                rows = future.result()
                print(f"{name} · {len(rows)} 条")
                for item in rows:
                    if urlsplit(item["url"]).scheme not in ("http", "https"):
                        continue
                    key = canonical(item["url"])
                    if not key:
                        continue
                    saved = unique.setdefault(key, item)
                    if item.get("stars") is not None:
                        saved["stars"] = item["stars"]
                    if item.get("signals"):
                        saved["signals"] = item["signals"]
                    sources = saved.setdefault("sources", [])
                    if item["source"] not in sources:
                        sources.append(item["source"])
            except Exception as exc:
                print(f"[采集失败] {name} {type(exc).__name__}")
    return list(unique.values())


def fetch_page_context(item):
    """Only a genuine repository README qualifies for A. Never pass error pages to the model."""
    try:
        with httpx.Client(timeout=10, headers=request_headers(), follow_redirects=True) as client:
            signals = repo_signals(client, item["url"])
            if signals:
                item["signals"] = signals
            resp = get(client, item["url"])
            soup = BeautifulSoup(resp.text, "html.parser")
            for node in soup.select("script,style,nav,footer,header,form,noscript"):
                node.decompose()
            readme = soup.select_one("article.markdown-body") if (
                resp.url.host == "github.com" and len(resp.url.path.strip("/").split("/")) == 2
            ) else None
            content = readme or soup.select_one("main,article") or soup
            text = " ".join(content.get_text(" ", strip=True).split())
            if len(text) >= 160 and not re.search(
                r"just a moment|challenge-platform|verify (you are|you're) human|access denied|enable javascript and cookies",
                text[:1000], re.I
            ):
                return ("A" if readme else "B", text[:5000])
    except (ValueError, httpx.HTTPError) as exc:
        print(f"[正文不可用] {item['title']} {type(exc).__name__}")
    summary = " ".join(item["description"].split())
    return ("C", summary) if summary else ("D", "")
