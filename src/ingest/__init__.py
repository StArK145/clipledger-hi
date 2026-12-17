"""Deterministic source ingestion modules for ClipLedger-HI."""

from dataclasses import dataclass


@dataclass(frozen=True)
class IngestedSource:
    source_type: str
    source_url: str
    title: str
    license_name: str
    attribution: str
    raw_text: str
