"""Unit tests for Pydantic v2 contracts and sample-dry-run fixture."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from src.models import ApprovedBundle, SceneBlock, SceneSpec, WordTimestamp

ROOT_DIR = Path(__file__).resolve().parent.parent


def test_sample_dry_run_approved_json_validates() -> None:
    fixture = ROOT_DIR / "episodes" / "sample-dry-run" / "approved.json"
    data = json.loads(fixture.read_text(encoding="utf-8"))
    bundle = ApprovedBundle.model_validate(data)
    assert bundle.episode.slug == "sample-dry-run"
    assert bundle.episode.part_number == 1
    assert len(bundle.claim_ledger.claims) >= 3
    assert 45 <= bundle.episode.estimated_words <= 95


def test_scene_spec_rejects_invalid_duration() -> None:
    with pytest.raises(ValidationError):
        SceneSpec(
            slug="bad-dur",
            total_duration_ms=10000,  # below 24000 minimum
            source_badge="Source: Test",
            scenes=[
                SceneBlock(scene_id="s1", template="hook_title", start_ms=0, duration_ms=3000, heading="H1"),
                SceneBlock(scene_id="s2", template="concept_card", start_ms=3000, duration_ms=3000, heading="H2"),
                SceneBlock(scene_id="s3", template="stat_compare", start_ms=6000, duration_ms=4000, heading="H3"),
            ],
            captions=[WordTimestamp(word="test", start_ms=0, end_ms=500)],
        )
