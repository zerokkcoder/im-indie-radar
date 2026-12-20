import os
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import httpx

from src.fetcher import fetch_all_sources, github, hn, issues, product_hunt, repo_signals, star_snapshot

TRENDING_HTML = """<html><body>
<article class="Box-row">
  <h2><a href="/foo/ai-agent">foo/ai-agent</a></h2>
  <p>An AI agent framework</p>
  <a href="/foo/ai-agent/stargazers">1,234</a>
</article>
<article class="Box-row">
  <h2><a href="/bar/cookbook">bar/cookbook</a></h2>
  <p>Recipe book</p>
  <a href="/bar/cookbook/stargazers">99</a>
</article>
</body></html>"""

PH_FEED = """<?xml version="1.0"?>
<rss version="2.0"><channel><title>PH</title>
<item><title>AI Tool</title>
<link>https://producthunt.com/posts/ai-tool</link>
<description>&lt;p&gt;A neat AI tool&lt;/p&gt;</description></item>
<item><title>Cooking Book</title>
<link>https://producthunt.com/posts/cook</link>
<description>recipes</description></item>
</channel></rss>"""


def client_for(routes):
    """routes: dict of exact URL -> (status, body). body str or dict(list) for JSON."""
    def handler(request):
        url = str(request.url)
        for pattern, (status, body) in routes.items():
            if pattern in url:
                if isinstance(body, (dict, list)):
                    return httpx.Response(status, json=body)
                return httpx.Response(status, text=body)
        return httpx.Response(404, text="not found")
    return httpx.Client(transport=httpx.MockTransport(handler))


class Scrapers(unittest.TestCase):
    def test_github_trending_parses_fields_and_filters_by_interest(self):
        with client_for({"github.com/trending": (200, TRENDING_HTML)}) as client:
            rows = github(client, "daily")
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row["id"], "gh_foo/ai-agent")
        self.assertEqual(row["url"], "https://github.com/foo/ai-agent")
        self.assertEqual(row["stars"], 1234)
        self.assertIn("AI agent", row["description"])

    def test_github_trending_without_stars_keeps_none(self):
        html = """<article class="Box-row"><h2><a href="/foo/ai-agent">foo/ai-agent</a></h2>
        <p>AI agent</p></article>"""
        with client_for({"github.com/trending": (200, html)}) as client:
            rows = github(client, "daily")
        self.assertEqual(len(rows), 1)
        self.assertIsNone(rows[0]["stars"])

    def test_product_hunt_feed_filters_and_parses_summary(self):
        with client_for({"producthunt.com/feed": (200, PH_FEED)}) as client:
            rows = product_hunt(client)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["title"], "AI Tool")
        self.assertEqual(rows[0]["description"], "A neat AI tool")
        self.assertTrue(rows[0]["id"].startswith("ph_"))

    def test_hn_deduplicates_ids_and_filters_by_title(self):
        routes = {
            "topstories.json": (200, [1, 2]),
            "showstories.json": (200, [2, 3]),
            "askstories.json": (200, []),
            "/item/1.json": (200, {"title": "An AI agent", "url": "https://example.com/a",
                                   "text": "<p>hello</p>"}),
            "/item/2.json": (200, {"title": "Another LLM tool", "url": "https://example.com/b"}),
            "/item/3.json": (200, {"title": "Cooking tips", "url": "https://example.com/c"}),
        }
        with client_for(routes) as client:
            rows = hn(client)
        self.assertEqual(len(rows), 2)
        self.assertEqual([r["id"] for r in rows], ["hn_1", "hn_2"])
        self.assertEqual(rows[0]["description"], "hello")
        self.assertEqual(rows[1]["url"], "https://example.com/b")

    def test_issues_skips_pull_requests_and_validates_repo(self):
        issues_json = [
            {"id": 10, "title": "Bug", "body": "text", "html_url": "https://github.com/foo/bar/issues/10"},
            {"id": 11, "title": "PR", "html_url": "https://github.com/foo/bar/pull/11",
             "pull_request": {}},
        ]
        with client_for({"api.github.com/repos/foo/bar/issues": (200, issues_json)}) as client:
            rows = issues(client, "foo/bar")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["id"], "issue_10")
        self.assertEqual(rows[0]["source"], "GitHub Issues")
        with client_for({}) as client:
            with self.assertRaises(ValueError):
                issues(client, "not-a-repo")

    def test_star_snapshot_validates_url_and_reads_stars(self):
        bad = "https://example.com/foo/bar"
        with client_for({}) as client:
            self.assertEqual(star_snapshot(client, bad), [])
        url = "https://github.com/foo/bar"
        data = {"description": "desc", "stargazers_count": 42}
        with client_for({"api.github.com/repos/foo/bar": (200, data)}) as client:
            rows = star_snapshot(client, url)
        self.assertEqual(len(rows), 1)
        self.assertTrue(rows[0]["snapshot"])
        self.assertEqual(rows[0]["stars"], 42)
        self.assertEqual(rows[0]["description"], "desc")

    def test_repo_signals_read_only_real_github_facts(self):
        now = datetime.now(timezone.utc)
        recent = (now - timedelta(days=1)).isoformat().replace("+00:00", "Z")
        old = (now - timedelta(days=30)).isoformat().replace("+00:00", "Z")
        routes = {
            "api.github.com/repos/foo/bar/commits": (200, [
                {"commit": {"author": {"date": recent}}},
                {"commit": {"author": {"date": old}}},
            ]),
            "api.github.com/repos/foo/bar": (200, {
                "stargazers_count": 123, "forks_count": 45, "open_issues_count": 6,
                "pushed_at": recent,
            }),
        }
        with client_for(routes) as client:
            signals = repo_signals(client, "https://github.com/foo/bar")
        self.assertEqual(signals["stars"], 123)
        self.assertEqual(signals["forks"], 45)
        self.assertEqual(signals["open_issues"], 6)
        self.assertEqual(signals["commits_7d"], 1)
        self.assertEqual(signals["commits_sampled"], 2)
        with client_for({}) as client:
            self.assertEqual(repo_signals(client, "https://github.com/foo/bar"), {})
        self.assertEqual(repo_signals(client_for({}), "https://example.com/foo/bar"), {})


class Aggregation(unittest.TestCase):
    def test_fetch_all_sources_dedupes_by_url_merges_sources_and_drops_non_http(self):
        base = dict(title="A repo", description="d", source="GitHub Trending", stars=5)
        row_a = dict(base, id="gh_a", url="https://github.com/a/b")
        row_b = dict(base, id="ph_x", url="https://github.com/A/B/?utm=1", source="Product Hunt")
        row_bad = dict(base, id="bad", url="ftp://example.com/x")
        with patch.dict(os.environ, {}, clear=True), \
                patch("src.fetcher.github", side_effect=[[row_a, row_bad], [row_a]]), \
                patch("src.fetcher.product_hunt", return_value=[row_b]), \
                patch("src.fetcher.hn", return_value=[]):
            rows = fetch_all_sources()
        self.assertEqual(len(rows), 1)
        merged = rows[0]
        self.assertEqual(merged["url"], "https://github.com/a/b")
        self.assertEqual(merged["sources"], ["GitHub Trending", "Product Hunt"])
        self.assertEqual(merged["stars"], 5)

    def test_fetch_all_sources_isolates_failed_source(self):
        good = dict(id="gh_a", title="A", url="https://github.com/a/b",
                    description="d", source="GitHub Trending")
        with patch.dict(os.environ, {}, clear=True), \
                patch("src.fetcher.github", side_effect=RuntimeError("boom")), \
                patch("src.fetcher.product_hunt", return_value=[good]), \
                patch("src.fetcher.hn", return_value=[]):
            rows = fetch_all_sources()
        self.assertEqual([r["id"] for r in rows], ["gh_a"])
