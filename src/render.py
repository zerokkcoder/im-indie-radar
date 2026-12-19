import html
import re
from urllib.parse import urlsplit

import markdown
from bs4 import BeautifulSoup


def safe_link(url):
    try:
        parts = urlsplit(url)
        return bool(parts.hostname and parts.scheme in ("https", "http"))
    except ValueError:
        return False


def render_md(raw: str, strip_heading: bool = False) -> str:
    if strip_heading:
        raw = re.sub(r"^#\s+.*?\n+", "", raw.strip(), count=1)
    # Older reports used bare URLs for project links.
    raw = re.sub(r"(\*\*原址链接\*\*\s*[：:]\s*)(https?://[^\s<>]+)", r"\1<\2>", raw)
    soup = BeautifulSoup(markdown.markdown(raw, extensions=["extra", "sane_lists"]), "html.parser")
    allowed = set("h1 h2 h3 h4 p br a strong em ul ol li code pre blockquote hr table thead tbody tr th td".split())
    for node in soup.find_all(True):
        if node.name not in allowed:
            node.unwrap()
            continue
        href = node.get("href", "")
        node.attrs = {}
        if node.name == "a" and safe_link(href):
            node["href"] = href
            node["rel"] = "noopener noreferrer"
    return str(soup)


def plain(value):
    return html.escape(" ".join(value.split()), quote=False)
