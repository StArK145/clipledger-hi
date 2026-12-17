# ClipLedger-HI

A `$0/month`, cloud-only, multi-agent video studio running on **GitHub Actions (`ubuntu-24.04`)** that converts verifiable coding tutorials and docs into **3 × ~30-second vertical (1080×1920) Hindi explainer Shorts/Reels**, gated by a **GitHub PR review**.

## Architecture

1. **Workflow A (`ingest_and_draft.yml`)** — Runs daily at `00:30 UTC` (`06:00 AM IST`), on issues labeled `ready-to-draft`, or via `workflow_dispatch`:
   - Pings Supabase (`SELECT id FROM public.sources LIMIT 1;`) to keep the Free project active.
   - Ingests a source (Wikipedia REST API, official docs/releases, single-URL article respecting `robots.txt`, or pasted YouTube transcript via `.github/ISSUE_TEMPLATE/submit_tutorial.yml`).
   - Runs a 4-node **LangGraph** pipeline: `planner` (`gemini-3.5-flash-lite`) → `scriptwriter` (`openai/gpt-oss-120b`) → `auditor` (Python `>= 8`-word n-gram guard + `qwen/qwen3.8-27b`) → `finalize`.
   - Commits `episodes/<series-slug>/pending_bundle.json` + `REVIEW.md` on `draft/<run_id>` and opens a PR.
2. **Human PR Gate** — Review `REVIEW.md` against `ClaimLedger` quotes, copy/edit approved parts into `episodes/<slug>/approved.json`, and merge into `main`.
3. **Workflow B (`render_and_publish.yml`)** — Triggers on `push` to `main` touching `episodes/**/approved.json` (or `workflow_dispatch` with `dry_run=true`):
   - Synthesizes Hindi narration with **Kokoro-82M ONNX** (`espeak-ng`/`misaki` Hindi G2P; `Piper hi_IN` stubbed for Phase 4 A/B testing).
   - Aligns Groq `whisper-large-v3` word timestamps back onto `display_text` tokens.
   - Maps scenes via `choreographer` (`openai/gpt-oss-20b`) and renders `1080×1920` @ `30fps` HTML/CSS/GSAP via **HyperFrames** + `config/theme.json` CSS tokens.
   - Muxes `-14 LUFS` audio with FFmpeg, generates `.srt` + cover PNG, verifies with `ffprobe`, and publishes to **YouTube Shorts** + **Telegram** (Phase 1 Reels relay) with `sha256(slug:channel)` idempotency keys.

## Local Verification & Dry Run

```bash
pip install -r requirements.txt
pytest -q
DRY_RUN=true python scripts/run_ingest.py --dry-run
```

To test the full HyperFrames render pipeline locally (requires `ffmpeg`, `espeak-ng`, `fonts-noto-core`, and Node.js 22+):

```bash
cd video_engine && npm install && cd ..
python scripts/download_models.py
DRY_RUN=true python scripts/run_render.py --episode-slug sample-dry-run --dry-run
```

## Security & Free-Tier Guardrails

- **No `pull_request_target`** — Workflow B triggers strictly on `push` to `main`.
- **Zero paid fallbacks** — `config/models.yaml` and `src/llm_router.py` block non-`:free` OpenRouter models and enforce a `>= 65s` per-model Groq cooldown, `300s` timeout, `reasoning_format="hidden"`, and `<think>` tag regex stripping.
- **No secrets in Git** — `.env`, `*.mp4`, `*.wav`, and model weights are gitignored.
