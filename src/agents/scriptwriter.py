"""Node 2: Scriptwriter — drafts 3 standalone ~30s Hindi EpisodeScripts."""

from __future__ import annotations

import json

from pydantic import BaseModel, Field

from src.agents.planner import SeriesPlan
from src.llm_router import FreeLLMRouter
from src.models import EpisodeScript, SpokenLine


class ScriptBatch(BaseModel):
    episodes: list[EpisodeScript] = Field(min_length=3, max_length=3)


def _dry_run_episodes(plan: SeriesPlan) -> list[EpisodeScript]:
    episodes: list[EpisodeScript] = []
    for part in (1, 2, 3):
        slug = f"{plan.series_id}-part-{part}"
        episodes.append(
            EpisodeScript(
                slug=slug,
                series_id=plan.series_id,
                part_number=part,
                title_hi=f"{plan.claim_ledger.source_title[:55]} — Part {part} #shorts",
                description_summary_hi=f"Part {part}: {plan.part_angles[part - 1]}",
                hook_line=f"क्या आप जानते हैं {plan.part_angles[part - 1]} क्यों ज़रूरी है?",
                lines=[
                    SpokenLine(
                        line_id=1,
                        tts_text="आज हम समझेंगे कि हैश टेबल डेटा को इतनी तेज़ी से कैसे ढूँढता है।",
                        display_text="आज हम समझेंगे कि hash table data को इतनी तेज़ी से कैसे ढूँढता है।",
                        claim_refs=["c1"],
                    ),
                    SpokenLine(
                        line_id=2,
                        tts_text="लीनियर सर्च में लिस्ट के हर एलिमेंट को देखना पड़ता है, जिसमें ओ ऑफ एन समय लगता है।",
                        display_text="Linear search में list के हर element को देखना पड़ता है, जिसमें O(n) समय लगता है।",
                        claim_refs=["c3"],
                    ),
                    SpokenLine(
                        line_id=3,
                        tts_text="जबकि हैश फंक्शन की को सीधे बकेट इंडेक्स में बदल कर ओ ऑफ वन लुकअप देता है।",
                        display_text="जबकि hash function key को सीधे bucket index में बदल कर O(1) lookup देता है।",
                        claim_refs=["c1", "c2"],
                    ),
                ],
                code_snippet="d = {'a': 1}\nval = d.get('a')  # O(1) avg",
                code_lang="python",
                source_badge=plan.claim_ledger.attribution_line,
                youtube_tags=["python", "coding", "hindi", "shorts"],
                estimated_words=52,
            )
        )
    return episodes


def run_scriptwriter(
    plan: SeriesPlan,
    router: FreeLLMRouter,
    revision_notes: list[str] | None = None,
    dry_run: bool = False,
) -> list[EpisodeScript]:
    if dry_run and not router.settings.groq_api_key:
        return _dry_run_episodes(plan)

    notes_block = "\n".join(revision_notes) if revision_notes else "None"
    prompt = (
        "Draft 3 standalone ~30-second high-retention Hindi explainer Shorts (68-88 words each) from this ClaimLedger.\n"
        "Story-Arc & Creative Rules:\n"
        "1. Follow a 4-Act Story Arc: (a) 0-2s concrete visual problem hook, (b) why the obvious/naive way fails, "
        "(c) the 'Aha!' physical or technical mechanism, (d) sharp payoff.\n"
        "2. Explain with a crisp visual metaphor first, then connect to technical/code details.\n"
        "3. Separate `tts_text` (pure Devanagari with phonetic tech terms like 'कॉफ़रडैम' or 'ओ ऑफ एन') from "
        "`display_text` (Devanagari + exact English terms like Cofferdam, O(n), dict).\n"
        "4. Do NOT copy 8 or more consecutive words from the source quotes.\n"
        "5. Cite valid claim_ids in `claim_refs` for every SpokenLine.\n\n"
        f"Revision Notes: {notes_block}\n"
        f"SeriesPlan JSON:\n{plan.model_dump_json(indent=2)}"
    )
    res = router.complete(
        role="scriptwriter",
        messages=[
            {"role": "system", "content": "Output valid JSON matching ScriptBatch schema only."},
            {"role": "user", "content": prompt},
        ],
        response_model=ScriptBatch,
    )
    batch = ScriptBatch.model_validate(json.loads(res.content))
    return batch.episodes
