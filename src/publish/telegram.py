"""Telegram Bot API publisher for Phase 1 Reels relay and review alerts."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import httpx

from src.config import get_settings
from src.models import ApprovedBundle


def send_telegram_reel(
    mp4_path: Path,
    cover_png_path: Optional[Path],
    bundle: ApprovedBundle,
) -> str:
    settings = get_settings()
    if not settings.telegram_bot_token or not settings.telegram_chat_id:
        raise RuntimeError("TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID must be set.")

    ep = bundle.episode
    caption = (
        f"🎬 *{ep.title_hi}*\n"
        f"{ep.description_summary_hi}\n\n"
        f"📌 {ep.source_badge}\n"
        f"#HindiCoding #Shorts #Reels"
    )[:1024]

    url = f"https://api.telegram.org/bot{settings.telegram_bot_token}/sendVideo"
    with mp4_path.open("rb") as video_fh:
        files = {"video": (mp4_path.name, video_fh, "video/mp4")}
        if cover_png_path and cover_png_path.exists():
            with cover_png_path.open("rb") as thumb_fh:
                files["thumbnail"] = (cover_png_path.name, thumb_fh, "image/png")
                resp = httpx.post(
                    url,
                    data={
                        "chat_id": settings.telegram_chat_id,
                        "caption": caption,
                        "parse_mode": "Markdown",
                        "supports_streaming": "true",
                    },
                    files=files,
                    timeout=120.0,
                )
        else:
            resp = httpx.post(
                url,
                data={
                    "chat_id": settings.telegram_chat_id,
                    "caption": caption,
                    "parse_mode": "Markdown",
                    "supports_streaming": "true",
                },
                files=files,
                timeout=120.0,
            )

    resp.raise_for_status()
    payload = resp.json()
    if not payload.get("ok"):
        raise RuntimeError(f"Telegram API error: {payload}")
    return str(payload["result"]["message_id"])
