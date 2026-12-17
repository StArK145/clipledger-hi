"""Unit tests for Hindi display_text caption alignment and SRT generation."""

from __future__ import annotations

from src.media.aligner import (
    align_display_tokens_proportional,
    align_tokens_to_timestamps,
    tokenize_display_text,
)
from src.media.captions import build_srt


def test_align_tokens_exact_match_preserves_display_tokens() -> None:
    display = "Python dict O(1) lookup देता है"
    tokens = tokenize_display_text(display)
    whisper_words = [
        {"word": "पाइथन", "start": 0.2, "end": 0.6},
        {"word": "डिक्ट", "start": 0.6, "end": 1.0},
        {"word": "ओ", "start": 1.0, "end": 1.4},
        {"word": "लुकअप", "start": 1.4, "end": 1.9},
        {"word": "देता", "start": 1.9, "end": 2.2},
        {"word": "है", "start": 2.2, "end": 2.5},
    ]
    aligned = align_tokens_to_timestamps(tokens, whisper_words, total_duration_ms=3000)
    assert [w.word for w in aligned] == tokens
    assert aligned[2].word == "O(1)"
    assert aligned[2].start_ms == 1000
    assert aligned[2].end_ms == 1400


def test_align_tokens_proportional_when_counts_differ() -> None:
    tokens = ["list", "में", "O(n)", "time", "लगता", "है"]
    whisper_words = [
        {"word": "लिस्ट", "start": 0.5, "end": 1.2},
        {"word": "में", "start": 1.2, "end": 1.8},
        {"word": "समय", "start": 1.8, "end": 2.9},
    ]
    aligned = align_tokens_to_timestamps(tokens, whisper_words, total_duration_ms=3500)
    assert len(aligned) == len(tokens)
    assert all(w.end_ms > w.start_ms for w in aligned)
    assert aligned[0].start_ms == 500
    assert aligned[-1].end_ms >= 2900


def test_build_srt_formats_cues() -> None:
    caps = align_display_tokens_proportional("Python dict O(1) fast है", total_duration_ms=3000)
    srt = build_srt(caps, words_per_cue=3)
    assert "1\n" in srt
    assert "-->" in srt
    assert "O(1)" in srt
