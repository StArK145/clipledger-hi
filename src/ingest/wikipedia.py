"""Wikipedia REST API ingestor requiring descriptive WIKI_USER_AGENT."""

from __future__ import annotations

from urllib.parse import quote

import httpx
from bs4 import BeautifulSoup

from src.config import get_settings
from src.ingest import IngestedSource


def fetch_wikipedia_topic(topic: str) -> IngestedSource:
    settings = get_settings()
    if not settings.wiki_user_agent:
        raise RuntimeError("WIKI_USER_AGENT must be set for Wikipedia REST API requests.")

    headers = {"User-Agent": settings.wiki_user_agent, "Accept": "application/json"}
    encoded = quote(topic.replace(" ", "_"), safe="")
    summary_url = f"https://en.wikipedia.org/api/rest_v1/page/summary/{encoded}"
    resp = httpx.get(summary_url, headers=headers, timeout=30.0, follow_redirects=True)
    resp.raise_for_status()
    summary_data = resp.json()

    page_url = summary_data.get("content_urls", {}).get("desktop", {}).get(
        "page", f"https://en.wikipedia.org/wiki/{encoded}"
    )
    title = summary_data.get("title", topic)
    extract = summary_data.get("extract", "")

    # Fetch full mobile-html or html for richer technical context
    html_url = f"https://en.wikipedia.org/api/rest_v1/page/html/{encoded}"
    html_resp = httpx.get(
        html_url,
        headers={"User-Agent": settings.wiki_user_agent},
        timeout=30.0,
        follow_redirects=True,
    )
    body_text = extract
    if html_resp.status_code == 200:
        soup = BeautifulSoup(html_resp.text, "html.parser")
        for tag in soup(["script", "style", "nav", "table"]):
            tag.decompose()
        paragraphs = [p.get_text(" ", strip=True) for p in soup.find_all("p") if p.get_text(strip=True)]
        if paragraphs:
            body_text = "\n\n".join(paragraphs[:18])

    return IngestedSource(
        source_type="wikipedia",
        source_url=page_url,
        title=f"{title} — Wikipedia",
        license_name="CC BY-SA 4.0",
        attribution="Source: Wikipedia (CC BY-SA 4.0)",
        raw_text=body_text[:18000],
    )
