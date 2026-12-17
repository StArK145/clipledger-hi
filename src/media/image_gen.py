"""Free-tier scene image generator using Cloudflare Workers AI (@cf/black-forest-labs/flux-1-schnell)."""

from __future__ import annotations

import base64
from pathlib import Path
from typing import Optional

import httpx

from src.config import get_settings

FLUX_MODEL = "@cf/black-forest-labs/flux-1-schnell"
USER_AGENT = "ClipLedger-HI/1.0 (+https://github.com/clipledger-hi)"


def generate_scene_image(prompt: str, out_jpg: Path, steps: int = 4) -> Optional[Path]:
    """Generate a 3D-style scene illustration via Cloudflare Workers AI free tier.

    Returns `out_jpg` on success, or `None` if Cloudflare credentials are absent or the request fails.
    """
    settings = get_settings()
    if not settings.cloudflare_account_id or not settings.cloudflare_api_token:
        return None
    if not prompt.strip():
        return None

    url = (
        f"https://api.cloudflare.com/client/v4/accounts/"
        f"{settings.cloudflare_account_id}/ai/run/{FLUX_MODEL}"
    )
    headers = {
        "Authorization": f"Bearer {settings.cloudflare_api_token}",
        "Content-Type": "application/json",
        "User-Agent": USER_AGENT,
    }
    payload = {
        "prompt": prompt[:2000],
        "steps": max(1, min(8, steps)),
    }

    try:
        resp = httpx.post(url, headers=headers, json=payload, timeout=90.0)
        resp.raise_for_status()
        data = resp.json()
        if not data.get("success"):
            return None
        b64 = data.get("result", {}).get("image")
        if not b64:
            return None
        out_jpg.parent.mkdir(parents=True, exist_ok=True)
        out_jpg.write_bytes(base64.b64decode(b64))
        return out_jpg
    except Exception:  # noqa: BLE001
        return None
