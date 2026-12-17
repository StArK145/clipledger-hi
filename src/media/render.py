"""HyperFrames lint/check/render + FFmpeg -14 LUFS muxing + ffprobe QA."""

from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass
from pathlib import Path

from src.config import VIDEO_ENGINE_DIR


@dataclass(frozen=True)
class RenderArtifacts:
    mp4_path: Path
    cover_png_path: Path
    raw_mp4_path: Path
    duration_sec: float
    size_bytes: int


def _run_cmd(cmd: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
    proc = subprocess.run(
        cmd,
        cwd=str(cwd),
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(
            f"Command failed ({proc.returncode}): {' '.join(cmd)}\n"
            f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
        )
    return proc


def lint_and_check_project(project_dir: Path) -> None:
    """Run HyperFrames lint and check gates before rendering."""
    _run_cmd(["npx", "--no-install", "hyperframes", "lint", str(project_dir), "--json"], cwd=VIDEO_ENGINE_DIR)
    try:
        _run_cmd(["npx", "--no-install", "hyperframes", "check", str(project_dir), "--json"], cwd=VIDEO_ENGINE_DIR)
    except RuntimeError as exc:
        checks_dir = project_dir / ".hyperframes" / "artifacts" / "checks"
        reports = sorted(checks_dir.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True) if checks_dir.exists() else []
        detail = reports[0].read_text(encoding="utf-8")[:2000] if reports else ""
        raise RuntimeError(f"{exc}\nCHECK REPORT:\n{detail}") from exc


def render_hyperframes_video(project_dir: Path, raw_mp4: Path) -> Path:
    """Render HyperFrames HTML composition to raw MP4."""
    raw_mp4.parent.mkdir(parents=True, exist_ok=True)
    _run_cmd(
        [
            "npx",
            "--no-install",
            "hyperframes",
            "render",
            str(project_dir),
            "--fps",
            "30",
            "--quality",
            "looks",
            "--chroma-subsampling",
            "444",
            "--output",
            str(raw_mp4),
        ],
        cwd=VIDEO_ENGINE_DIR,
    )
    return raw_mp4


def mux_audio_loudnorm(raw_mp4: Path, wav_path: Path, final_mp4: Path, target_lufs: int = -14) -> Path:
    """Mux WAV narration onto rendered MP4 with FFmpeg -14 LUFS loudness normalization."""
    final_mp4.parent.mkdir(parents=True, exist_ok=True)
    _run_cmd(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(raw_mp4),
            "-i",
            str(wav_path),
            "-map",
            "0:v:0",
            "-map",
            "1:a:0",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-crf",
            "18",
            "-preset",
            "medium",
            "-movflags",
            "+faststart",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-af",
            f"loudnorm=I={target_lufs}:TP=-1.5:LRA=11,apad",
            "-shortest",
            str(final_mp4),
        ],
        cwd=final_mp4.parent,
    )
    return final_mp4


def extract_cover_png(final_mp4: Path, cover_png: Path, timestamp_sec: str = "00:00:01.000") -> Path:
    """Extract a crisp 1080x1920 cover PNG frame from the final MP4."""
    cover_png.parent.mkdir(parents=True, exist_ok=True)
    _run_cmd(
        [
            "ffmpeg",
            "-y",
            "-ss",
            timestamp_sec,
            "-i",
            str(final_mp4),
            "-vframes",
            "1",
            str(cover_png),
        ],
        cwd=final_mp4.parent,
    )
    return cover_png


def verify_mp4_qa(final_mp4: Path, min_size_bytes: int = 500_000) -> tuple[float, int]:
    """Verify final MP4 exists, >500 KB, duration 24-38s, valid video + non-silent audio."""
    if not final_mp4.exists():
        raise FileNotFoundError(f"Final MP4 does not exist: {final_mp4}")

    size_bytes = final_mp4.stat().st_size
    if size_bytes < min_size_bytes:
        raise RuntimeError(f"Final MP4 too small ({size_bytes} bytes < {min_size_bytes} bytes).")

    probe = _run_cmd(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration:stream=codec_type",
            "-of",
            "json",
            str(final_mp4),
        ],
        cwd=final_mp4.parent,
    )
    data = json.loads(probe.stdout)
    streams = {s.get("codec_type") for s in data.get("streams", [])}
    if "video" not in streams or "audio" not in streams:
        raise RuntimeError(f"Final MP4 missing required streams (found: {streams}).")

    duration_sec = float(data["format"]["duration"])
    if not (24.0 <= duration_sec <= 38.0):
        raise RuntimeError(f"Final MP4 duration {duration_sec:.2f}s outside 24-38s Shorts range.")

    # Verify audio is non-silent using volumedetect
    vol = subprocess.run(
        [
            "ffmpeg",
            "-i",
            str(final_mp4),
            "-af",
            "volumedetect",
            "-f",
            "null",
            "-",
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    if "mean_volume: -91.0 dB" in vol.stderr or "max_volume: -91.0 dB" in vol.stderr:
        raise RuntimeError("Final MP4 audio stream appears completely silent (-91.0 dB).")

    return duration_sec, size_bytes


def render_pipeline(
    project_dir: Path,
    wav_path: Path,
    output_dir: Path,
    slug: str,
    target_lufs: int = -14,
) -> RenderArtifacts:
    """Run full HyperFrames lint/check/render + FFmpeg mux + cover + ffprobe QA."""
    lint_and_check_project(project_dir)
    raw_mp4 = output_dir / f"{slug}.raw.mp4"
    final_mp4 = output_dir / f"{slug}.mp4"
    cover_png = output_dir / f"{slug}.cover.png"

    render_hyperframes_video(project_dir, raw_mp4)
    mux_audio_loudnorm(raw_mp4, wav_path, final_mp4, target_lufs=target_lufs)
    extract_cover_png(final_mp4, cover_png)
    duration_sec, size_bytes = verify_mp4_qa(final_mp4)

    return RenderArtifacts(
        mp4_path=final_mp4,
        cover_png_path=cover_png,
        raw_mp4_path=raw_mp4,
        duration_sec=duration_sec,
        size_bytes=size_bytes,
    )
