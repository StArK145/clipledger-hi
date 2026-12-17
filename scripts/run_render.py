"""Workflow B entrypoint: TTS -> Whisper alignment -> SceneSpec -> HyperFrames render -> Publish."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.agents.choreographer import build_scene_spec
from src.config import EPISODES_DIR, VIDEO_ENGINE_DIR, get_settings
from src.db import SupabaseLedger
from src.media.aligner import align_audio_to_display
from src.media.captions import write_srt
from src.media.composer import compose_hyperframes_html
from src.media.image_gen import generate_scene_image
from src.media.render import render_pipeline
from src.media.tts_kokoro import KokoroTTSProvider
from src.media.tts_piper import PiperTTSProvider
from src.models import ApprovedBundle
from src.publish.telegram import send_telegram_reel
from src.publish.youtube import upload_youtube_short


def make_idempotency_key(slug: str, channel: str) -> str:
    return hashlib.sha256(f"{slug}:{channel}".encode("utf-8")).hexdigest()


def run_render_for_episode(approved_path: Path, dry_run: bool = False, cleanup_build: bool = False) -> dict[str, str]:
    settings = get_settings()
    effective_dry_run = dry_run or settings.dry_run

    raw_data = json.loads(approved_path.read_text(encoding="utf-8"))
    bundle = ApprovedBundle.model_validate(raw_data)
    ep = bundle.episode
    slug = ep.slug

    build_dir = VIDEO_ENGINE_DIR / "build" / slug
    build_dir.mkdir(parents=True, exist_ok=True)
    wav_path = build_dir / f"{slug}.wav"

    tts_text = " ".join(line.tts_text for line in ep.lines)
    display_text = " ".join(line.display_text for line in ep.lines)

    provider = (
        PiperTTSProvider()
        if bundle.voice_provider == "piper"
        else KokoroTTSProvider(cache_dir=settings.cache_dir)
    )
    tts_speed = float(settings.theme.get("audio", {}).get("speed", 1.08))
    tts_res = provider.synthesize(tts_text, wav_path, voice_id=bundle.voice_id, speed=tts_speed)

    total_duration_ms = max(24000, min(38000, tts_res.duration_ms + 800))
    captions = align_audio_to_display(
        wav_path=wav_path,
        display_text=display_text,
        total_duration_ms=total_duration_ms,
        dry_run=effective_dry_run,
    )

    scene_spec = build_scene_spec(
        episode=ep,
        captions=captions,
        total_duration_ms=total_duration_ms,
        dry_run=effective_dry_run,
    )

    assets_dir = build_dir / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)
    for idx, sc in enumerate(scene_spec.scenes):
        if sc.image_prompt and not sc.image_path:
            img_out = assets_dir / f"scene_{idx + 1}.jpg"
            generated = generate_scene_image(sc.image_prompt, img_out)
            if generated is not None:
                sc.image_path = f"./assets/{img_out.name}"

    compose_hyperframes_html(
        spec=scene_spec,
        part_number=ep.part_number,
        total_parts=3,
        build_dir=build_dir,
        theme=settings.theme,
    )

    srt_path = write_srt(captions, build_dir / f"{slug}.srt")
    target_lufs = int(settings.theme.get("audio", {}).get("target_lufs", -14))
    artifacts = render_pipeline(
        project_dir=build_dir,
        wav_path=wav_path,
        output_dir=build_dir,
        slug=slug,
        target_lufs=target_lufs,
    )

    result: dict[str, str] = {
        "slug": slug,
        "mp4_path": str(artifacts.mp4_path),
        "srt_path": str(srt_path),
        "cover_png_path": str(artifacts.cover_png_path),
        "duration_sec": f"{artifacts.duration_sec:.2f}",
        "dry_run": str(effective_dry_run).lower(),
    }

    if effective_dry_run:
        print(f"[DRY_RUN] Render proof succeeded: {result}")
        return result

    ledger = SupabaseLedger.from_settings(settings)
    yt_key = make_idempotency_key(slug, "youtube")
    if not ledger.is_published(yt_key):
        yt_id = upload_youtube_short(
            mp4_path=artifacts.mp4_path,
            cover_png_path=artifacts.cover_png_path,
            srt_path=srt_path,
            bundle=bundle,
        )
        ledger.record_publish(slug=slug, channel="youtube", idempotency_key=yt_key, external_id=yt_id, status="SUCCESS")
        result["youtube_video_id"] = yt_id

    tg_key = make_idempotency_key(slug, "telegram_ig")
    if not ledger.is_published(tg_key):
        tg_msg_id = send_telegram_reel(
            mp4_path=artifacts.mp4_path,
            cover_png_path=artifacts.cover_png_path,
            bundle=bundle,
        )
        ledger.record_publish(
            slug=slug, channel="telegram_ig", idempotency_key=tg_key, external_id=tg_msg_id, status="SUCCESS"
        )
        result["telegram_message_id"] = tg_msg_id

    if cleanup_build and build_dir.exists():
        shutil.rmtree(build_dir, ignore_errors=True)

    return result


def main() -> int:
    parser = argparse.ArgumentParser(description="Render and publish an approved ClipLedger-HI episode.")
    parser.add_argument("--episode-slug", required=True, help="Folder name under episodes/ (e.g. sample-dry-run).")
    parser.add_argument("--dry-run", action="store_true", help="Skip YouTube/Telegram/Supabase writes.")
    parser.add_argument("--cleanup", action="store_true", help="Delete build directory after publishing.")
    args = parser.parse_args()

    approved_path = EPISODES_DIR / args.episode_slug / "approved.json"
    if not approved_path.exists():
        raise FileNotFoundError(f"Approved episode bundle not found: {approved_path}")

    res = run_render_for_episode(approved_path, dry_run=args.dry_run, cleanup_build=args.cleanup)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
