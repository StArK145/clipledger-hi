"""Node 1: Planner — extracts verified ClaimLedger + 3-part series plan."""

from __future__ import annotations

import json
import re

from pydantic import BaseModel, Field

from src.ingest import IngestedSource
from src.llm_router import FreeLLMRouter
from src.models import Claim, ClaimLedger


class SeriesPlan(BaseModel):
    series_id: str
    part_angles: list[str] = Field(min_length=3, max_length=3)
    claim_ledger: ClaimLedger


def _slugify(text: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9]+", "-", text.lower()).strip("-")
    return s[:48] or "clipledger-series"


def run_planner(source: IngestedSource, router: FreeLLMRouter, dry_run: bool = False) -> SeriesPlan:
    if dry_run and not router.settings.gemini_api_key and not router.settings.groq_api_key:
        sid = _slugify(source.title)
        return SeriesPlan(
            series_id=sid,
            part_angles=[
                "Part 1: Core mechanism & O(1) vs O(n) intuition",
                "Part 2: Hash collisions & bucket probing",
                "Part 3: Practical Python dict performance tips",
            ],
            claim_ledger=ClaimLedger(
                source_url=source.source_url,
                source_title=source.title,
                license_name=source.license_name,
                attribution_line=source.attribution,
                claims=[
                    Claim(
                        claim_id="c1",
                        claim="A hash table uses a hash function to compute an array index.",
                        exact_quote="It uses a hash function to compute an index into an array of buckets or slots.",
                        url=source.source_url,
                        published_or_checked_date="2026-12-17",
                    ),
                    Claim(
                        claim_id="c2",
                        claim="Average lookup time complexity is O(1).",
                        exact_quote="In a well-dimensioned hash table, the average time complexity for each lookup is O(1).",
                        url=source.source_url,
                        published_or_checked_date="2026-12-17",
                    ),
                    Claim(
                        claim_id="c3",
                        claim="Linear search in a list takes O(n) time.",
                        exact_quote="linear search in an unsorted list checks elements sequentially and takes O(n) time.",
                        url=source.source_url,
                        published_or_checked_date="2026-12-17",
                    ),
                ],
            ),
        )

    prompt = (
        "You are a technical fact extractor. Given the public coding source below, extract 3 to 10 "
        "verifiable claims with exact quotes from the text, and propose 3 standalone 30-second video angles.\n\n"
        f"Title: {source.title}\nURL: {source.source_url}\nLicense: {source.license_name}\n"
        f"Attribution: {source.attribution}\n\nSource Text:\n{source.raw_text[:12000]}"
    )
    res = router.complete(
        role="planner",
        messages=[
            {"role": "system", "content": "Output valid JSON matching the SeriesPlan schema only."},
            {"role": "user", "content": prompt},
        ],
        response_model=SeriesPlan,
    )
    return SeriesPlan.model_validate(json.loads(res.content))
