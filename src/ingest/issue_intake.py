"""GitHub Issue intake parser for manual YouTube transcripts (.vtt/text) and single URLs."""

from __future__ import annotations

import re

from src.ingest import IngestedSource


def clean_vtt_transcript(text: str) -> str:
    """Strip WebVTT headers and timestamps into clean prose."""
    lines: list[str] = []
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.upper().startswith("WEBVTT"):
            continue
        if re.match(r"^\d{2}:\d{2}(:\d{2})?\.\d{3}\s+-->\s+", line):
            continue
        if line.isdigit():
            continue
        line = re.sub(r"<[^>]+>", "", line)
        lines.append(line)
    return " ".join(lines)


def parse_issue_form_body(issue_body: str) -> dict[str, str]:
    """Parse GitHub Issue Form markdown sections into structured fields."""
    sections = re.split(r"^###\s+", issue_body.strip(), flags=re.MULTILINE)
    parsed: dict[str, str] = {}
    for sec in sections:
        if not sec.strip():
            continue
        lines = sec.splitlines()
        key = lines[0].strip().lower()
        val = "\n".join(lines[1:]).strip()
        if val == "_No response_":
            val = ""
        parsed[key] = val
    return parsed


def ingest_from_issue_body(issue_body: str) -> IngestedSource:
    fields = parse_issue_form_body(issue_body)
    source_type = fields.get("source type", fields.get("source_type", "youtube_manual")).strip()
    source_url = fields.get("source url", fields.get("source_url", "")).strip()
    title = fields.get("title", "Submitted Coding Tutorial").strip()
    notes = fields.get("transcript or notes", fields.get("transcript_or_notes", "")).strip()

    if not source_url:
        raise ValueError("Issue form is missing required Source URL.")
    if source_type == "youtube_manual" and not notes:
        raise ValueError("youtube_manual intake requires pasted transcript or .vtt in Transcript or Notes.")

    cleaned = clean_vtt_transcript(notes)
    return IngestedSource(
        source_type=source_type,
        source_url=source_url,
        title=title,
        license_name="Submitted Reference",
        attribution=f"Reference: {title}",
        raw_text=cleaned[:18000],
    )
