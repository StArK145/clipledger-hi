"""Unit tests for publish_log idempotency keys and URL SHA-256 hashing."""

from __future__ import annotations

import hashlib

from scripts.run_render import make_idempotency_key
from src.db import url_sha256


def test_idempotency_key_is_deterministic_and_channel_scoped() -> None:
    k1 = make_idempotency_key("sample-dry-run", "youtube")
    k2 = make_idempotency_key("sample-dry-run", "youtube")
    k3 = make_idempotency_key("sample-dry-run", "telegram_ig")

    expected = hashlib.sha256(b"sample-dry-run:youtube").hexdigest()
    assert k1 == expected
    assert k1 == k2
    assert k1 != k3


def test_url_sha256_strips_whitespace() -> None:
    assert url_sha256("https://example.com") == url_sha256("  https://example.com  ")
