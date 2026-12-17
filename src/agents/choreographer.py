"""Node 4b: Choreographer — maps EpisodeScript + WordTimestamps onto SceneSpec."""

from __future__ import annotations

import json

from src.llm_router import FreeLLMRouter
from src.models import EpisodeScript, SceneBlock, SceneSpec, WordTimestamp


def _cofferdam_story_scenes(episode: EpisodeScript, total_duration_ms: int) -> list[SceneBlock]:
    s1 = int(total_duration_ms * 0.24)
    s2 = int(total_duration_ms * 0.26)
    s3 = int(total_duration_ms * 0.25)
    s4 = total_duration_ms - s1 - s2 - s3

    river_base = (
        '<rect x="0" y="0" width="900" height="760" rx="24" fill="#0B192C"/>'
        '<rect x="0" y="560" width="900" height="200" fill="#5C4033"/>'
        '<path d="M0 560 Q225 535 450 560 T900 560 L900 760 L0 760 Z" fill="#4A3228"/>'
    )
    waves = (
        '<g class="svg-wave" data-layout-allow-overflow>'
        '<rect x="-40" y="340" width="980" height="230" fill="rgba(56,189,248,0.45)"/>'
        '<path d="M-40 340 Q60 315 160 340 T360 340 T560 340 T760 340 T960 340" '
        'fill="none" stroke="#38BDF8" stroke-width="8" stroke-linecap="round"/>'
        '<path d="M-20 420 Q80 400 180 420 T380 420 T580 420 T780 420 T980 420" '
        'fill="none" stroke="#7DD3FC" stroke-width="4" opacity="0.6"/>'
        '</g>'
    )

    svg_1 = (
        '<svg viewBox="0 0 900 760" width="900" height="760" style="width: 100%; height: auto; display: block;" data-layout-allow-overflow xmlns="http://www.w3.org/2000/svg">'
        + river_base
        + waves
        + '<g class="svg-drop">'
        '<rect x="395" y="140" width="110" height="90" rx="12" fill="#94A3B8" stroke="#F59E0B" stroke-width="4"/>'
        '<text x="450" y="196" text-anchor="middle" fill="#0D1117" font-size="28" font-weight="bold">CEMENT</text>'
        '</g>'
        '<path class="svg-draw" d="M470 390 Q580 410 740 430" stroke="#F59E0B" stroke-width="8" stroke-dasharray="14 10" fill="none"/>'
        '<circle class="svg-pulse" cx="620" cy="415" r="18" fill="#F59E0B"/>'
        '<circle class="svg-pulse" cx="720" cy="430" r="14" fill="#F59E0B"/>'
        '</svg>'
    )

    svg_2 = (
        '<svg viewBox="0 0 900 760" width="900" height="760" style="width: 100%; height: auto; display: block;" data-layout-allow-overflow xmlns="http://www.w3.org/2000/svg">'
        + river_base
        + waves
        + '<g class="svg-drop">'
        '<rect x="270" y="250" width="32" height="360" rx="4" fill="#CBD5E1" stroke="#38BDF8" stroke-width="3"/>'
        '<rect x="598" y="250" width="32" height="360" rx="4" fill="#CBD5E1" stroke="#38BDF8" stroke-width="3"/>'
        '<rect x="260" y="240" width="380" height="22" rx="6" fill="#64748B"/>'
        '</g>'
        '<ellipse class="svg-pulse" cx="450" cy="250" rx="190" ry="26" fill="none" stroke="#22C55E" stroke-width="5"/>'
        '</svg>'
    )

    svg_3 = (
        '<svg viewBox="0 0 900 760" width="900" height="760" style="width: 100%; height: auto; display: block;" data-layout-allow-overflow xmlns="http://www.w3.org/2000/svg">'
        + river_base
        + waves
        + '<rect x="302" y="340" width="296" height="225" fill="#0B192C"/>'
        '<rect class="svg-drain" x="302" y="345" width="296" height="220" fill="rgba(56,189,248,0.68)"/>'
        '<rect x="270" y="250" width="32" height="360" rx="4" fill="#CBD5E1" stroke="#38BDF8" stroke-width="3"/>'
        '<rect x="598" y="250" width="32" height="360" rx="4" fill="#CBD5E1" stroke="#38BDF8" stroke-width="3"/>'
        '<rect x="395" y="190" width="110" height="60" rx="10" fill="#22C55E"/>'
        '<text x="450" y="230" text-anchor="middle" fill="#0D1117" font-size="28" font-weight="bold">PUMP</text>'
        '<path class="svg-draw" d="M450 250 L450 520" stroke="#94A3B8" stroke-width="12" fill="none"/>'
        '<path class="svg-draw" d="M490 220 Q640 180 760 320" stroke="#38BDF8" stroke-width="12" stroke-linecap="round" fill="none"/>'
        '</svg>'
    )

    svg_4 = (
        '<svg viewBox="0 0 900 760" width="900" height="760" style="width: 100%; height: auto; display: block;" data-layout-allow-overflow xmlns="http://www.w3.org/2000/svg">'
        + river_base
        + waves
        + '<rect x="302" y="340" width="296" height="225" fill="#0B192C"/>'
        '<rect x="270" y="260" width="32" height="350" rx="4" fill="#CBD5E1" stroke="#38BDF8" stroke-width="3"/>'
        '<rect x="598" y="260" width="32" height="350" rx="4" fill="#CBD5E1" stroke="#38BDF8" stroke-width="3"/>'
        '<g class="svg-rise">'
        '<rect x="370" y="200" width="160" height="385" rx="10" fill="#94A3B8" stroke="#F0F6FC" stroke-width="4"/>'
        '<rect x="340" y="545" width="220" height="55" rx="8" fill="#64748B"/>'
        '</g>'
        '<g class="svg-drop">'
        '<rect x="40" y="135" width="820" height="65" rx="12" fill="#22C55E" stroke="#F0F6FC" stroke-width="4"/>'
        '<text x="450" y="177" text-anchor="middle" fill="#0D1117" font-size="30" font-weight="bold">BRIDGE DECK</text>'
        '</g>'
        '</svg>'
    )

    return [
        SceneBlock(
            scene_id="scene-1-river-problem",
            template="story_scene",
            start_ms=0,
            duration_ms=s1,
            heading="01 • FLOWING RIVER",
            subtext="तेज़ बहाव में सीधा cement बह जाता है",
            svg_markup=svg_1,
            image_prompt=(
                "3D Blender cutaway illustration of a fast flowing blue river with concrete being poured "
                "and washing away in strong currents, clean engineering educational animation style, dramatic lighting, vertical framing"
            ),
        ),
        SceneBlock(
            scene_id="scene-2-cofferdam-walls",
            template="story_scene",
            start_ms=s1,
            duration_ms=s2,
            heading="02 • COFFERDAM",
            subtext="Steel Sheet Piles से पानी को चारों ओर से रोका",
            svg_markup=svg_2,
            image_prompt=(
                "3D Blender cutaway engineering illustration of interlocking steel sheet piles hammered into a riverbed "
                "forming a circular watertight cofferdam wall inside a flowing river, crisp architectural lighting"
            ),
        ),
        SceneBlock(
            scene_id="scene-3-dewatering",
            template="story_scene",
            start_ms=s1 + s2,
            duration_ms=s3,
            heading="03 • DEWATERING",
            subtext="Water Pump से अंदर का सारा पानी बाहर निकाला",
            svg_markup=svg_3,
            image_prompt=(
                "3D Blender cutaway engineering illustration of industrial water pumps draining water out of a steel cofferdam "
                "in a river, revealing a dry excavated riverbed pit inside, clean educational 3D render"
            ),
        ),
        SceneBlock(
            scene_id="scene-4-pillar-bridge",
            template="story_scene",
            start_ms=s1 + s2 + s3,
            duration_ms=max(2000, s4),
            heading="04 • BRIDGE PILLAR",
            subtext="सूखी नींव में मज़बूत Bridge Pillar तैयार!",
            svg_markup=svg_4,
            image_prompt=(
                "3D Blender cutaway engineering illustration of a solid reinforced concrete bridge pier built inside a dry cofferdam "
                "supporting a modern highway bridge deck over a blue river, cinematic daylight, 3D educational animation"
            ),
        ),
    ]


def _build_deterministic_scenes(episode: EpisodeScript, total_duration_ms: int) -> list[SceneBlock]:
    if not episode.code_snippet and ("cofferdam" in episode.series_id.lower() or "bridge" in episode.series_id.lower()):
        return _cofferdam_story_scenes(episode, total_duration_ms)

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
        f"Allowed templates: story_scene, hook_title, concept_card, code_diff, flow_diagram, stat_compare.\n"
        f"For visual story scenes, use template='story_scene' with a 900x760 inline <svg> in `svg_markup` "
        f"(using classes .svg-wave, .svg-drop, .svg-drain, .svg-rise, .svg-draw, .svg-pulse).\n"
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
