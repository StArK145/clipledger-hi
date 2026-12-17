"""Deterministic ingest router with SHA-256 dedupe and DRY_RUN fixture support."""

from __future__ import annotations

from src.config import get_settings
from src.db import SupabaseLedger
from src.ingest import IngestedSource
from src.ingest.issue_intake import ingest_from_issue_body
from src.ingest.official_docs import fetch_official_doc
from src.ingest.web_article import fetch_single_web_article
from src.ingest.wikipedia import fetch_wikipedia_topic

DRY_RUN_FIXTURE_SOURCE = IngestedSource(
    source_type="wikipedia",
    source_url="https://en.wikipedia.org/wiki/Hash_table",
    title="Hash table — Wikipedia",
    license_name="CC BY-SA 4.0",
    attribution="Source: Wikipedia (CC BY-SA 4.0)",
    raw_text=(
        "A hash table is a data structure that implements an associative array or dictionary. "
        "It uses a hash function to compute an index into an array of buckets or slots, from which "
        "the desired value can be found. In a well-dimensioned hash table, the average time complexity "
        "for each lookup is O(1), independent of the number of elements stored in the table. "
        "By contrast, linear search in an unsorted list checks elements sequentially and takes O(n) time."
    ),
)


def select_and_ingest(
    ledger: SupabaseLedger,
    issue_body: str | None = None,
    topic: str | None = None,
    dry_run: bool = False,
) -> IngestedSource:
    settings = get_settings()
    if dry_run or settings.dry_run:
        if issue_body:
            return ingest_from_issue_body(issue_body)
        return DRY_RUN_FIXTURE_SOURCE

    if issue_body:
        src = ingest_from_issue_body(issue_body)
        if src.source_type == "web_article" and len(src.raw_text) < 200:
            policy = settings.sources_cfg.get("single_url_article_policy", {})
            return fetch_single_web_article(
                src.source_url,
                title=src.title,
                respect_robots=bool(policy.get("respect_robots_txt", True)),
                rate_limit_sec=float(policy.get("rate_limit_sec", 5)),
            )
        return src

    if topic:
        return fetch_wikipedia_topic(topic)

    # Rotate through configured Wikipedia topics, skipping already-ingested URLs
    wiki_cfg = settings.sources_cfg.get("wikipedia_topics", {})
    for item in wiki_cfg.get("items", []):
        candidate_url = f"https://en.wikipedia.org/wiki/{item}"
        if not ledger.source_exists(candidate_url):
            return fetch_wikipedia_topic(item)

    # Fallback to official feeds
    for feed in settings.sources_cfg.get("official_feeds", []):
        if not ledger.source_exists(feed["url"]):
            return fetch_official_doc(feed["url"], feed["name"], feed.get("license", "Official Doc"))

    raise RuntimeError("All configured seed sources have already been ingested.")
