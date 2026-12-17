"""Pluggable Text-to-Speech provider interface."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class TTSResult:
    wav_path: Path
    sample_rate: int
    duration_ms: int
    provider: str
    voice_id: str


class TTSProvider(ABC):
    """Abstract base class for Hindi TTS engines."""

    provider_name: str = "base"

    @abstractmethod
    def synthesize(self, text: str, out_wav: Path, voice_id: str, speed: float = 1.0) -> TTSResult:
        """Synthesize `text` to `out_wav` and return metadata."""
        raise NotImplementedError
