"""Node 4b: Choreographer — maps EpisodeScript + WordTimestamps onto SceneSpec."""

from __future__ import annotations

import json

from src.llm_router import FreeLLMRouter
from src.models import EpisodeScript, SceneBlock, SceneSpec, WordTimestamp


def _build_deterministic_scenes(episode: EpisodeScript, total_duration_ms: int) -> list[SceneBlock]:
    hook_dur = 3200
    remaining = max(18000, total_duration_ms - hook_dur)
    slice_dur = remaining // 3
    last_dur = total_duration_ms - hook_dur - (slice_dur * 2)

    scenes: list[SceneBlock] = [
        SceneBlock(
            scene_id="scene-1-hook",
            template="hook_title",
            start_ms=0,
            duration_ms=hook_dur,
            heading=episode.hook_line,
            subtext=episode.description_summary_hi,
        ),
        SceneBlock(
            scene_id="scene-2-concept",
            template="concept_card",
            start_ms=hook_dur,
            duration_ms=slice_dur,
            heading=episode.title_hi.replace("#shorts", "").strip(),
            items=[line.display_text for line in episode.lines[:3]],
        ),
    ]

    if episode.code_snippet:
        scenes.append(
            SceneBlock(
                scene_id="scene-3-code",
                template="code_diff",
                start_ms=hook_dur + slice_dur,
                duration_ms=slice_dur,
                heading="Code Comparison",
                code_before="# Slower linear scan\nO(n) time",
                code_after=episode.code_snippet,
            )
        )
    else:
        scenes.append(
            SceneBlock(
                scene_id="scene-3-flow",
                template="flow_diagram",
                start_ms=hook_dur + slice_dur,
                duration_ms=slice_dur,
                heading="Execution Flow",
                items=[line.display_text for line in episode.lines[:3]],
            )
        )

    is_code_episode = bool(episode.code_snippet)
    bar_values = (
        [
            {"label": "List Search", "value": "O(n)", "pct": 92},
            {"label": "Dict Lookup", "value": "O(1)", "pct": 18},
        ]
        if is_code_episode
        else [
            {"label": "Direct Pour (Wet)", "value": "Fails", "pct": 92},
            {"label": "Cofferdam (Dry)", "value": "100% Solid", "pct": 22},
        ]
    )

    scenes.append(
        SceneBlock(
            scene_id="scene-4-stat",
            template="stat_compare",
            start_ms=hook_dur + slice_dur * 2,
            duration_ms=max(2000, last_dur),
            heading="Before vs After" if not is_code_episode else "Complexity Impact",
            subtext=episode.source_badge,
            bar_values=bar_values,
        )
    )
    return scenes


def build_scene_spec(
    episode: EpisodeScript,
    captions: list[WordTimestamp],
    total_duration_ms: int,
    dry_run: bool = False,
) -> SceneSpec:
    clamped_total = max(24000, min(38000, total_duration_ms))
    router = FreeLLMRouter()

    if dry_run and not router.settings.groq_api_key:
        scenes = _build_deterministic_scenes(episode, clamped_total)
        return SceneSpec(
            slug=episode.slug,
            total_duration_ms=clamped_total,
            source_badge=episode.source_badge,
            scenes=scenes,
            captions=captions,
        )

    prompt = (
        "Map this approved Hindi EpisodeScript and total_duration_ms onto 3 to 5 HyperFrames SceneBlocks.\n"
        f"Allowed templates: hook_title, concept_card, code_diff, flow_diagram, stat_compare.\n"
        f"total_duration_ms: {clamped_total}\n"
        f"EpisodeScript:\n{episode.model_dump_json(indent=2)}\n"
        "Include the provided captions list verbatim or let the caller attach captions."
    )
    try:
        res = router.complete(
            role="choreographer",
            messages=[
                {"role": "system", "content": "Output valid JSON matching SceneSpec schema only."},
                {"role": "user", "content": prompt},
            ],
            response_model=SceneSpec,
        )
        spec = SceneSpec.model_validate(json.loads(res.content))
        spec.captions = captions
        spec.total_duration_ms = clamped_total
        spec.slug = episode.slug
        spec.source_badge = episode.source_badge
        return spec
    except Exception:  # noqa: BLE001
        # Deterministic fallback if strict schema output drifts
        scenes = _build_deterministic_scenes(episode, clamped_total)
        return SceneSpec(
            slug=episode.slug,
            total_duration_ms=clamped_total,
            source_badge=episode.source_badge,
            scenes=scenes,
            captions=captions,
        )
