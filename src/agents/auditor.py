"""Node 3: Auditor — deterministic >=8-word n-gram overlap guard + cross-model fact audit."""

from __future__ import annotations

import json
import re

from src.llm_router import FreeLLMRouter
from src.models import AuditResult, ClaimLedger, EpisodeScript


def _normalize_words(text: str) -> list[str]:
    return re.findall(r"[\w\u0900-\u097F]+", text.lower())


def max_consecutive_word_overlap(source_text: str, candidate_text: str) -> int:
    """Return the length of the longest consecutive word n-gram shared by source and candidate."""
    src_words = _normalize_words(source_text)
    cand_words = _normalize_words(candidate_text)
    if not src_words or not cand_words:
        return 0

    # Build index of positions in src_words for each word
    positions: dict[str, list[int]] = {}
    for idx, w in enumerate(src_words):
        positions.setdefault(w, []).append(idx)

    best = 0
    for c_idx, word in enumerate(cand_words):
        for s_idx in positions.get(word, []):
            run = 0
            while (
                c_idx + run < len(cand_words)
                and s_idx + run < len(src_words)
                and cand_words[c_idx + run] == src_words[s_idx + run]
            ):
                run += 1
            if run > best:
                best = run
    return best


def run_auditor(
    episode: EpisodeScript,
    ledger: ClaimLedger,
    source_raw_text: str,
    router: FreeLLMRouter,
    max_ngram_threshold: int = 8,
    dry_run: bool = False,
) -> AuditResult:
    combined_script = " ".join(
        [episode.hook_line, *(line.display_text for line in episode.lines), *(line.tts_text for line in episode.lines)]
    )
    corpus = " ".join([source_raw_text, *(c.exact_quote for c in ledger.claims)])
    overlap = max_consecutive_word_overlap(corpus, combined_script)

    if overlap >= max_ngram_threshold:
        return AuditResult(
            verdict="revise",
            max_ngram_overlap=overlap,
            unsupported_claims=[],
            ymyl_risk=False,
            hinglish_readability_notes=[
                f"Detected {overlap} consecutive overlapping words (limit < {max_ngram_threshold}). Paraphrase in Hindi."
            ],
        )

    valid_ids = {c.claim_id for c in ledger.claims}
    missing_refs = [
        ref for line in episode.lines for ref in line.claim_refs if ref not in valid_ids
    ]
    if missing_refs:
        return AuditResult(
            verdict="revise",
            max_ngram_overlap=overlap,
            unsupported_claims=sorted(set(missing_refs)),
            ymyl_risk=False,
            hinglish_readability_notes=["Unknown claim_refs cited; align references with ClaimLedger."],
        )

    if dry_run and not router.settings.groq_api_key and not router.settings.gemini_api_key:
        return AuditResult(
            verdict="human_review",
            max_ngram_overlap=overlap,
            unsupported_claims=[],
            ymyl_risk=False,
            hinglish_readability_notes=[],
        )

    prompt = (
        "Audit this Hindi coding Short script against the ClaimLedger. "
        "Verify factual alignment, check for YMYL/medical/financial advice, and note any awkward Hinglish.\n\n"
        f"ClaimLedger:\n{ledger.model_dump_json(indent=2)}\n\n"
        f"EpisodeScript:\n{episode.model_dump_json(indent=2)}"
    )
    res = router.complete(
        role="auditor",
        messages=[
            {"role": "system", "content": "Output valid JSON matching AuditResult schema only."},
            {"role": "user", "content": prompt},
        ],
        response_model=AuditResult,
    )
    audit = AuditResult.model_validate(json.loads(res.content))
    audit.max_ngram_overlap = max(audit.max_ngram_overlap, overlap)
    if overlap >= max_ngram_threshold and audit.verdict == "human_review":
        audit.verdict = "revise"
    return audit
