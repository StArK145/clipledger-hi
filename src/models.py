"""Pydantic v2 data contracts for ClipLedger-HI."""

from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field


class Claim(BaseModel):
    claim_id: str
    claim: str
    exact_quote: str
    url: str
    published_or_checked_date: str


class ClaimLedger(BaseModel):
    source_url: str
    source_title: str
    license_name: str
    attribution_line: str
    claims: list[Claim] = Field(min_length=3, max_length=15)


class SpokenLine(BaseModel):
    line_id: int
    tts_text: str = Field(description="Devanagari Hindi with phonetic tech terms for TTS")
    display_text: str = Field(description="Devanagari Hindi preserving exact English code tokens")
    claim_refs: list[str] = Field(min_length=1)


class EpisodeScript(BaseModel):
    slug: str
    series_id: str
    part_number: Literal[1, 2, 3]
    title_hi: str = Field(max_length=95)
    description_summary_hi: str
    hook_line: str
    lines: list[SpokenLine] = Field(min_length=3, max_length=7)
    code_snippet: Optional[str] = Field(default=None, max_length=260)
    code_lang: Optional[Literal["python", "javascript", "sql", "bash", "json"]] = None
    source_badge: str
    youtube_tags: list[str] = Field(default_factory=list, max_length=8)
    estimated_words: int = Field(ge=45, le=95)


class AuditResult(BaseModel):
    verdict: Literal["human_review", "revise", "abort"]
    max_ngram_overlap: int
    unsupported_claims: list[str] = Field(default_factory=list)
    ymyl_risk: bool = False
    hinglish_readability_notes: list[str] = Field(default_factory=list)


class PendingBundle(BaseModel):
    series_id: str
    generated_at: str
    claim_ledger: ClaimLedger
    episodes: list[EpisodeScript] = Field(min_length=1, max_length=3)
    audits: dict[str, AuditResult]


class ApprovedBundle(BaseModel):
    schema_version: Literal["1.0"] = "1.0"
    approved_by: Optional[str] = None
    voice_provider: Literal["kokoro", "piper"] = "kokoro"
    voice_id: str = "hf_alpha"
    playlist_title: Optional[str] = None
    claim_ledger: ClaimLedger
    episode: EpisodeScript


class WordTimestamp(BaseModel):
    word: str
    start_ms: int = Field(ge=0)
    end_ms: int = Field(gt=0)


class SceneBlock(BaseModel):
    scene_id: str
    template: Literal["hook_title", "concept_card", "code_diff", "flow_diagram", "stat_compare", "story_scene"]
    start_ms: int = Field(ge=0)
    duration_ms: int = Field(ge=1500, le=18000)
    heading: str
    subtext: Optional[str] = None
    items: list[str] = Field(default_factory=list, max_length=4)
    code_before: Optional[str] = None
    code_after: Optional[str] = None
    bar_values: list[dict[str, str | float]] = Field(default_factory=list, max_length=4)
    highlight_words: list[str] = Field(default_factory=list, max_length=6)
    svg_markup: Optional[str] = None
    image_prompt: Optional[str] = None
    image_path: Optional[str] = None


class SceneSpec(BaseModel):
    slug: str
    total_duration_ms: int = Field(ge=24000, le=38000)
    fps: Literal[30] = 30
    width: Literal[1080] = 1080
    height: Literal[1920] = 1920
    source_badge: str
    scenes: list[SceneBlock] = Field(min_length=3, max_length=6)
    captions: list[WordTimestamp]
