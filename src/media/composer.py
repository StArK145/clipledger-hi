"""Compose HyperFrames HTML project from SceneSpec + theme.json."""

from __future__ import annotations

from pathlib import Path
import shutil
from typing import Any

from jinja2 import Environment, FileSystemLoader, select_autoescape

from src.config import VIDEO_ENGINE_DIR, load_theme_config
from src.models import SceneSpec


def _sec(ms: int) -> str:
    return f"{ms / 1000.0:.3f}"


def compose_hyperframes_html(
    spec: SceneSpec,
    part_number: int = 1,
    total_parts: int = 3,
    build_dir: Path | None = None,
    theme: dict[str, Any] | None = None,
) -> Path:
    """Render SceneSpec into `video_engine/build/<slug>/index.html`."""
    templates_dir = VIDEO_ENGINE_DIR / "templates"
    env = Environment(
        loader=FileSystemLoader(str(templates_dir)),
        autoescape=select_autoescape(["html", "xml"]),
    )

    active_theme = theme or load_theme_config()
    target_dir = build_dir or (VIDEO_ENGINE_DIR / "build" / spec.slug)
    target_dir.mkdir(parents=True, exist_ok=True)

    part_label = f"Part {part_number}/{total_parts}"
    scenes_rendered: list[str] = []
    for scene in spec.scenes:
        tpl = env.get_template(f"scenes/{scene.template}.html")
        scenes_rendered.append(
            tpl.render(
                scene=scene,
                start_sec=_sec(scene.start_ms),
                duration_sec=_sec(scene.duration_ms),
                part_label=part_label,
            )
        )

    # Group sequential words into 3-word kinetic caption phrases (non-overlapping on track 2)
    sanitized_words: list[dict[str, Any]] = []
    prev_end_ms = 0
    for cap in spec.captions:
        s_ms = max(cap.start_ms, prev_end_ms)
        e_ms = max(cap.end_ms, s_ms + 60)
        prev_end_ms = e_ms
        sanitized_words.append(
            {
                "word": cap.word,
                "start_ms": s_ms,
                "end_ms": e_ms,
                "start_sec": _sec(s_ms),
                "duration_sec": _sec(e_ms - s_ms),
            }
        )

    caption_phrases: list[dict[str, Any]] = []
    phrase_size = 3
    for i in range(0, len(sanitized_words), phrase_size):
        chunk = sanitized_words[i : i + phrase_size]
        p_start = chunk[0]["start_ms"]
        p_end = chunk[-1]["end_ms"]
        caption_phrases.append(
            {
                "start_sec": _sec(p_start),
                "duration_sec": _sec(max(120, p_end - p_start)),
                "words": chunk,
            }
        )

    # Copy GSAP locally into build/<slug>/assets/gsap.min.js to avoid ../ traversal
    gsap_src_file = VIDEO_ENGINE_DIR / "node_modules" / "gsap" / "dist" / "gsap.min.js"
    assets_dir = target_dir / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)
    if gsap_src_file.exists():
        shutil.copy2(gsap_src_file, assets_dir / "gsap.min.js")
    gsap_src = "./assets/gsap.min.js"

    base_tpl = env.get_template("base.html")
    html = base_tpl.render(
        title=spec.slug,
        theme=active_theme,
        spec=spec,
        total_duration_sec=_sec(spec.total_duration_ms),
        scenes_rendered=scenes_rendered,
        caption_phrases=caption_phrases,
        gsap_src=gsap_src,
    )

    out_html = target_dir / "index.html"
    out_html.write_text(html, encoding="utf-8")
    return out_html
