"""Single-URL web article ingestor respecting robots.txt and rate limits (no bulk crawl)."""

from __future__ import annotations

import time
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import httpx
from bs4 import BeautifulSoup

from src.ingest import IngestedSource

USER_AGENT = "ClipLedger-HI/1.0 (+https://github.com/clipledger-hi)"


def check_robots_allowed(url: str, user_agent: str = USER_AGENT) -> bool:
    parsed = urlparse(url)
    robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
    rp = RobotFileParser()
    try:
        resp = httpx.get(robots_url, headers={"User-Agent": user_agent}, timeout=15.0, follow_redirects=True)
        if resp.status_code >= 400:
            return True
        rp.parse(resp.text.splitlines())
        return rp.can_fetch(user_agent, url)
    except Exception:  # noqa: BLE001
        return False


def fetch_single_web_article(
    url: str,
    title: str | None = None,
    respect_robots: bool = True,
    rate_limit_sec: float = 5.0,
) -> IngestedSource:
    if respect_robots and not check_robots_allowed(url):
        raise PermissionError(f"robots.txt disallows fetching {url}")

    if rate_limit_sec > 0:
        time.sleep(min(rate_limit_sec, 5.0))

    resp = httpx.get(url, headers={"User-Agent": USER_AGENT}, timeout=30.0, follow_redirects=True)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")
    page_title = title or (soup.title.get_text(strip=True) if soup.title else url)
    for tag in soup(["script", "style", "nav", "footer", "aside"]):
        tag.decompose()
    main = soup.find("article") or soup.find("main") or soup.body or soup
    raw_text = main.get_text(" ", strip=True)
    if not raw_text:
        raise RuntimeError(f"Extracted empty text from {url}")

    domain = urlparse(url).netloc
    return IngestedSource(
        source_type="web_article",
        source_url=url,
        title=page_title,
        license_name="Attribution Required",
        attribution=f"Reference: {domain}",
        raw_text=raw_text[:18000],
    )
