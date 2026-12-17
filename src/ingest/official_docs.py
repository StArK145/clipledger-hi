"""Official documentation and release Atom feed ingestor."""

from __future__ import annotations

import xml.etree.ElementTree as ET

import httpx
from bs4 import BeautifulSoup

from src.ingest import IngestedSource

USER_AGENT = "ClipLedger-HI/1.0 (+https://github.com/clipledger-hi)"


def fetch_official_doc(url: str, name: str, license_name: str = "PSF / CC BY-SA") -> IngestedSource:
    resp = httpx.get(url, headers={"User-Agent": USER_AGENT}, timeout=30.0, follow_redirects=True)
    resp.raise_for_status()
    content_type = resp.headers.get("content-type", "").lower()

    if url.endswith(".atom") or "xml" in content_type or "atom" in content_type:
        root = ET.fromstring(resp.text)
        ns = {"atom": "http://www.w3.org/2005/Atom"}
        entries = root.findall("atom:entry", ns)[:5]
        chunks: list[str] = []
        for entry in entries:
            title_el = entry.find("atom:title", ns)
            summary_el = entry.find("atom:content", ns) or entry.find("atom:summary", ns)
            t_txt = title_el.text.strip() if title_el is not None and title_el.text else ""
            s_raw = summary_el.text if summary_el is not None and summary_el.text else ""
            s_txt = BeautifulSoup(s_raw, "html.parser").get_text(" ", strip=True)
            if t_txt or s_txt:
                chunks.append(f"{t_txt}\n{s_txt}")
        raw_text = "\n\n".join(chunks)
    else:
        soup = BeautifulSoup(resp.text, "html.parser")
        for tag in soup(["script", "style", "nav", "footer", "header"]):
            tag.decompose()
        main = soup.find("main") or soup.find("article") or soup.body or soup
        raw_text = main.get_text(" ", strip=True)

    return IngestedSource(
        source_type="official_doc",
        source_url=url,
        title=name,
        license_name=license_name,
        attribution=f"Source: {name} ({license_name})",
        raw_text=raw_text[:18000],
    )
