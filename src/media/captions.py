"""SRT subtitle generator from aligned WordTimestamp entries."""

from __future__ import annotations

from pathlib import Path

from src.models import WordTimestamp


def _format_srt_time(ms: int) -> str:
    ms = max(0, int(ms))
    hours, rem = divmod(ms, 3_600_000)
    minutes, rem = divmod(rem, 60_000)
    seconds, millis = divmod(rem, 1_000)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d},{millis:03d}"


def build_srt(captions: list[WordTimestamp], words_per_cue: int = 5) -> str:
    """Group word timestamps into readable SRT subtitle cues."""
    if not captions:
        return ""

    cues: list[str] = []
    for idx in range(0, len(captions), words_per_cue):
        chunk = captions[idx : idx + words_per_cue]
        cue_num = (idx // words_per_cue) + 1
        start_str = _format_srt_time(chunk[0].start_ms)
        end_str = _format_srt_time(chunk[-1].end_ms)
        text = " ".join(w.word for w in chunk)
        cues.append(f"{cue_num}\n{start_str} --> {end_str}\n{text}\n")
    return "\n".join(cues)


def write_srt(captions: list[WordTimestamp], out_path: Path, words_per_cue: int = 5) -> Path:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    content = build_srt(captions, words_per_cue=words_per_cue)
    out_path.write_text(content, encoding="utf-8")
    return out_path
