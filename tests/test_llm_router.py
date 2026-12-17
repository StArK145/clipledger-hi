"""Unit tests for reasoning-tag stripping, free-model guardrails, and >=65s Groq cooldown."""

from __future__ import annotations

import pytest

from src.llm_router import GroqCooldownTracker, strip_reasoning_tags, validate_free_model_id


def test_strip_reasoning_tags_removes_think_blocks() -> None:
    raw = "<think>internal chain of thought\nline 2</think>\n{\"verdict\": \"human_review\"}"
    assert strip_reasoning_tags(raw) == '{"verdict": "human_review"}'


def test_strip_reasoning_tags_handles_unclosed_tag() -> None:
    raw = "Valid prefix <reasoning>leaked tail"
    assert strip_reasoning_tags(raw) == "Valid prefix"


def test_validate_free_model_id_blocks_paid_openrouter() -> None:
    validate_free_model_id("openrouter/free")
    validate_free_model_id("openrouter/meta-llama/llama-3.3-70b-instruct:free")
    with pytest.raises(ValueError):
        validate_free_model_id("openrouter/openai/gpt-4o")


def test_groq_cooldown_enforces_65_seconds_per_model() -> None:
    now = [100.0]
    slept: list[float] = []

    def fake_clock() -> float:
        return now[0]

    def fake_sleep(sec: float) -> None:
        slept.append(sec)
        now[0] += sec

    tracker = GroqCooldownTracker(cooldown_sec=65.0, clock=fake_clock, sleeper=fake_sleep)
    model_a = "groq/openai/gpt-oss-120b"
    model_b = "groq/qwen/qwen3.8-27b"

    # First call to model_a: no wait
    assert tracker.wait_if_needed(model_a) == 0.0
    tracker.record_call(model_a)

    # Advance 20s and call a DIFFERENT Groq model: no wait
    now[0] += 20.0
    assert tracker.wait_if_needed(model_b) == 0.0
    tracker.record_call(model_b)

    # Call model_a again after only 20s -> must sleep 45s
    waited = tracker.wait_if_needed(model_a)
    assert waited == pytest.approx(45.0)
    assert slept == [45.0]
