"""Unit tests for >=8-word n-gram overlap guard in src/agents/auditor.py."""

from __future__ import annotations

from src.agents.auditor import max_consecutive_word_overlap, run_auditor
from src.llm_router import FreeLLMRouter
from src.models import Claim, ClaimLedger, EpisodeScript, SpokenLine


def _sample_ledger() -> ClaimLedger:
    return ClaimLedger(
        source_url="https://en.wikipedia.org/wiki/Hash_table",
        source_title="Hash table",
        license_name="CC BY-SA 4.0",
        attribution_line="Source: Wikipedia (CC BY-SA 4.0)",
        claims=[
            Claim(
                claim_id="c1",
                claim="Hash table computes array index.",
                exact_quote="A hash table uses a hash function to compute an index into an array of buckets",
                url="https://en.wikipedia.org/wiki/Hash_table",
                published_or_checked_date="2026-12-17",
            ),
            Claim(
                claim_id="c2",
                claim="Average lookup is O(1).",
                exact_quote="average time complexity for each lookup is O(1)",
                url="https://en.wikipedia.org/wiki/Hash_table",
                published_or_checked_date="2026-12-17",
            ),
            Claim(
                claim_id="c3",
                claim="Linear search is O(n).",
                exact_quote="linear search takes O(n) time",
                url="https://en.wikipedia.org/wiki/Hash_table",
                published_or_checked_date="2026-12-17",
            ),
        ],
    )


def test_ngram_overlap_detects_eight_or_more_words() -> None:
    source = "A hash table uses a hash function to compute an index into an array of buckets."
    copied = "आज हम जानेंगे कि a hash table uses a hash function to compute an index कैसे काम करता है।"
    overlap = max_consecutive_word_overlap(source, copied)
    assert overlap >= 8


def test_auditor_blocks_verbatim_overlap() -> None:
    ledger = _sample_ledger()
    ep = EpisodeScript(
        slug="overlap-test",
        series_id="test-series",
        part_number=1,
        title_hi="Hash Table Test #shorts",
        description_summary_hi="Test summary",
        hook_line="A hash table uses a hash function to compute an index",
        lines=[
            SpokenLine(line_id=1, tts_text="पहली लाइन", display_text="पहली line", claim_refs=["c1"]),
            SpokenLine(line_id=2, tts_text="दूसरी लाइन", display_text="दूसरी line", claim_refs=["c2"]),
            SpokenLine(line_id=3, tts_text="तीसरी लाइन", display_text="तीसरी line", claim_refs=["c3"]),
        ],
        source_badge="Source: Wikipedia",
        estimated_words=50,
    )
    res = run_auditor(
        episode=ep,
        ledger=ledger,
        source_raw_text=ledger.claims[0].exact_quote,
        router=FreeLLMRouter(),
        dry_run=True,
    )
    assert res.verdict == "revise"
    assert res.max_ngram_overlap >= 8
