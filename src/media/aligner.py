"""Groq Whisper verbose_json word alignment onto approved display_text tokens."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import httpx

from src.config import get_settings
from src.models import WordTimestamp

GROQ_TRANSCRIPTION_URL = "https://api.groq.com/openai/v1/audio/transcriptions"
MAX_WHISPER_BYTES = 25 * 1024 * 1024
USER_AGENT = "ClipLedger-HI/1.0 (+https://github.com/clipledger-hi)"


def tokenize_display_text(display_text: str) -> list[str]:
    """Split display_text into non-empty whitespace-delimited tokens."""
    return [tok for tok in display_text.strip().split() if tok]


def align_tokens_to_timestamps(
    display_tokens: list[str],
    whisper_words: list[dict[str, Any]],
    total_duration_ms: int,
) -> list[WordTimestamp]:
    """Map Whisper word timestamps onto display_text tokens sequentially with proportional fallback."""
    if not display_tokens:
        return []

    parsed_asr: list[tuple[int, int]] = []
    for item in whisper_words:
        start_s = float(item.get("start", 0.0))
        end_s = float(item.get("end", start_s + 0.1))
        s_ms = max(0, int(round(start_s * 1000)))
        e_ms = max(s_ms + 40, int(round(end_s * 1000)))
        parsed_asr.append((s_ms, e_ms))

    if not parsed_asr:
        return align_display_tokens_proportional(" ".join(display_tokens), total_duration_ms)

    n_disp = len(display_tokens)
    n_asr = len(parsed_asr)

    # Exact or near-exact match: 1-to-1 sequential mapping
    if n_disp == n_asr:
        return [
            WordTimestamp(word=tok, start_ms=s_ms, end_ms=e_ms)
            for tok, (s_ms, e_ms) in zip(display_tokens, parsed_asr)
        ]

    # Proportional interpolation across the ASR active speech span
    span_start = parsed_asr[0][0]
    span_end = max(parsed_asr[-1][1], span_start + n_disp * 50)
    span_len = span_end - span_start

    aligned: list[WordTimestamp] = []
    for idx, tok in enumerate(display_tokens):
        rel_start = idx / n_disp
        rel_end = (idx + 1) / n_disp
        s_ms = span_start + int(round(rel_start * span_len))
        e_ms = span_start + int(round(rel_end * span_len))
        if e_ms <= s_ms:
            e_ms = s_ms + 40
        aligned.append(WordTimestamp(word=tok, start_ms=s_ms, end_ms=e_ms))
    return aligned


def align_display_tokens_proportional(
    display_text: str,
    total_duration_ms: int,
    lead_in_ms: int = 250,
    tail_pad_ms: int = 250,
) -> list[WordTimestamp]:
    """Deterministic proportional word timing when ASR is skipped in DRY_RUN without API keys."""
    tokens = tokenize_display_text(display_text)
    if not tokens:
        return []
    usable_ms = max(len(tokens) * 60, total_duration_ms - lead_in_ms - tail_pad_ms)
    step = usable_ms / len(tokens)
    result: list[WordTimestamp] = []
    for idx, tok in enumerate(tokens):
        s_ms = lead_in_ms + int(round(idx * step))
        e_ms = lead_in_ms + int(round((idx + 1) * step))
        if e_ms <= s_ms:
            e_ms = s_ms + 50
        result.append(WordTimestamp(word=tok, start_ms=s_ms, end_ms=e_ms))
    return result


def fetch_groq_word_timestamps(wav_path: Path, model: str = "whisper-large-v3") -> list[dict[str, Any]]:
    """Call Groq Whisper verbose_json API for Hindi word-level timestamps."""
    settings = get_settings()
    if not settings.groq_api_key:
        raise RuntimeError("GROQ_API_KEY is not set.")
    size = wav_path.stat().st_size
    if size > MAX_WHISPER_BYTES:
        raise ValueError(f"Audio file {wav_path} exceeds Groq 25 MB Whisper limit ({size} bytes).")

    headers = {
        "Authorization": f"Bearer {settings.groq_api_key}",
        "User-Agent": USER_AGENT,
    }
    data = [
        ("model", model),
        ("language", "hi"),
        ("response_format", "verbose_json"),
        ("timestamp_granularities[]", "word"),
    ]
    with wav_path.open("rb") as fh:
        files = {"file": (wav_path.name, fh, "audio/wav")}
        resp = httpx.post(
            GROQ_TRANSCRIPTION_URL,
            headers=headers,
            data=data,
            files=files,
            timeout=300.0,
        )
    resp.raise_for_status()
    payload = resp.json()
    words = payload.get("words") or []
    if not isinstance(words, list):
        raise RuntimeError("Unexpected Whisper response: 'words' is not a list.")
    return words


def align_audio_to_display(
    wav_path: Path,
    display_text: str,
    total_duration_ms: int,
    dry_run: bool = False,
) -> list[WordTimestamp]:
    """Align rendered WAV speech onto approved display_text tokens."""
    settings = get_settings()
    tokens = tokenize_display_text(display_text)
    if not tokens:
        raise ValueError("display_text contains no tokens.")

    if dry_run and not settings.groq_api_key:
        return align_display_tokens_proportional(display_text, total_duration_ms)

    models_to_try = ["whisper-large-v3", "whisper-large-v3-turbo"]
    last_err: Exception | None = None
    for model in models_to_try:
        try:
            words = fetch_groq_word_timestamps(wav_path, model=model)
            return align_tokens_to_timestamps(tokens, words, total_duration_ms)
        except Exception as exc:  # noqa: BLE001
            last_err = exc
    raise RuntimeError(f"Groq Whisper alignment failed across all models: {last_err}") from last_err
