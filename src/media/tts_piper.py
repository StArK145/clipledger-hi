"""Piper hi_IN TTS adapter stub for Phase 4 A/B voice experiments.

Licensing note:
- Piper engine is GPL-3.0; check each individual `hi_IN` voice's `MODEL_CARD`
  before enabling in production or redistributing derived weights.
"""

from __future__ import annotations

from pathlib import Path

from src.media.tts_base import TTSProvider, TTSResult


class PiperTTSProvider(TTSProvider):
    """Stub adapter for Piper hi_IN voices."""

    provider_name = "piper"

    def __init__(self, model_dir: Path | None = None) -> None:
        self.model_dir = model_dir

    def synthesize(self, text: str, out_wav: Path, voice_id: str = "hi_IN-rohan-medium", speed: float = 1.0) -> TTSResult:
        raise NotImplementedError(
            "Piper hi_IN adapter is a Phase 4 A/B stub. "
            "Verify GPL-3.0 engine compatibility and per-voice MODEL_CARD license before enabling."
        )
