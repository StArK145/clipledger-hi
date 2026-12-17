"""Download Kokoro-82M ONNX weights into the ClipLedger model cache."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import httpx

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.config import get_settings

KOKORO_ASSETS = {
    "kokoro-v1.0.onnx": "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx",
    "voices-v1.0.bin": "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin",
}


def download_file(url: str, dest: Path, force: bool = False) -> Path:
    if dest.exists() and dest.stat().st_size > 1024 and not force:
        print(f"[cache hit] {dest} ({dest.stat().st_size} bytes)")
        return dest

    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = dest.with_suffix(dest.suffix + ".part")
    headers = {"User-Agent": "ClipLedger-HI/1.0 (model-downloader)"}

    print(f"[downloading] {url} -> {dest}")
    with httpx.stream("GET", url, headers=headers, follow_redirects=True, timeout=300.0) as resp:
        resp.raise_for_status()
        with tmp_path.open("wb") as fh:
            for chunk in resp.iter_bytes(chunk_size=1024 * 256):
                if chunk:
                    fh.write(chunk)
    tmp_path.replace(dest)
    print(f"[saved] {dest} ({dest.stat().st_size} bytes)")
    return dest


def ensure_kokoro_models(cache_dir: Path | None = None, force: bool = False) -> dict[str, Path]:
    settings = get_settings()
    target_dir = cache_dir or settings.cache_dir
    paths: dict[str, Path] = {}
    for filename, url in KOKORO_ASSETS.items():
        paths[filename] = download_file(url, target_dir / filename, force=force)
    return paths


def main() -> int:
    parser = argparse.ArgumentParser(description="Download Kokoro-82M ONNX models.")
    parser.add_argument("--force", action="store_true", help="Re-download even if cached.")
    args = parser.parse_args()
    ensure_kokoro_models(force=args.force)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
