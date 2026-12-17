"""Kokoro-82M ONNX Hindi TTS provider using misaki/espeak-ng G2P."""

from __future__ import annotations

from pathlib import Path

from src.config import get_settings
from src.media.tts_base import TTSProvider, TTSResult


class KokoroTTSProvider(TTSProvider):
    """Default $0/month ONNX TTS provider for Devanagari Hindi."""

    provider_name = "kokoro"

    def __init__(self, cache_dir: Path | None = None) -> None:
        settings = get_settings()
        self.cache_dir = cache_dir or settings.cache_dir
        self.model_path = self.cache_dir / "kokoro-v1.0.onnx"
        self.voices_path = self.cache_dir / "voices-v1.0.bin"

    def _phonemize_hindi(self, text: str) -> str:
        import subprocess

        proc = subprocess.run(
            ["espeak-ng", "-v", "hi", "-q", "--ipa=3"],
            input=text,
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=True,
        )
        phonemes = " ".join(proc.stdout.split())
        if not phonemes or not phonemes.strip():
            raise RuntimeError("Hindi G2P produced empty phoneme string.")
        return phonemes

    def synthesize(self, text: str, out_wav: Path, voice_id: str = "hf_alpha", speed: float = 1.0) -> TTSResult:
        if not text.strip():
            raise ValueError("TTS input text cannot be empty.")
        if not self.model_path.exists() or not self.voices_path.exists():
            raise FileNotFoundError(
                f"Kokoro model files missing in {self.cache_dir}. "
                "Run `python scripts/download_models.py` first."
            )

        import soundfile as sf
        from kokoro_onnx import Kokoro

        kokoro = Kokoro(str(self.model_path), str(self.voices_path))
        try:
            samples, sample_rate = kokoro.create(
                text,
                voice=voice_id,
                speed=speed,
                lang="hi",
            )
        except Exception:  # noqa: BLE001
            phonemes = self._phonemize_hindi(text)
            samples, sample_rate = kokoro.create(
                phonemes,
                voice=voice_id,
                speed=speed,
                is_phonemes=True,
            )

        out_wav.parent.mkdir(parents=True, exist_ok=True)
        sf.write(str(out_wav), samples, sample_rate)
        duration_ms = int(round((len(samples) / float(sample_rate)) * 1000))
        if duration_ms <= 0:
            raise RuntimeError("Kokoro synthesized 0ms of audio.")

        return TTSResult(
            wav_path=out_wav,
            sample_rate=int(sample_rate),
            duration_ms=duration_ms,
            provider=self.provider_name,
            voice_id=voice_id,
        )
