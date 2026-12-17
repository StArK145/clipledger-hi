# AGENT.md — ClipLedger-HI Operating Rules

You are implementing **ClipLedger-HI**, a `$0/month`, cloud-only, multi-agent video studio that converts verifiable coding tutorials and docs into serialized **30-second vertical (9:16) Hindi explainer videos** published via **YouTube Shorts** and **Instagram Reels** (Telegram relay in Phase 1).

Read `PROJECT.md` completely before creating or modifying files. Treat `PROJECT.md` as the architecture and schema source of truth.

## 1. Non-Negotiable Constraints

1. **Zero ongoing cost ($0/month, no credit card):** Never add paid APIs, paid SaaS dependencies, or uncapped paid fallback models to any routing chain.
2. **Cloud-only execution:** Everything must run ephemerally inside **GitHub Actions (`ubuntu-24.04`)**. Do not assume the user's laptop, GPU, Docker daemon, or persistent local server is running at runtime.
3. **Public repository security:**
   - Never hardcode, echo, log, or commit API keys, tokens, `.env`, or credentials.
   - Commit `.env.example` with empty placeholder keys only.
   - Never use `pull_request_target` (blocked by default on public repos since Dec 2, 2026). Workflow B triggers strictly on `push` to `main` touching `episodes/**/approved.json` (plus `workflow_dispatch`).
   - Do not commit rendered `.mp4`, `.wav`, or large binary assets to Git.
4. **No unverified claims or silent failures:**
   - Verify CLI flags (`npx hyperframes --help`), installed package versions, and current free-tier model IDs before pinning or hardcoding them.
   - Never swallow exceptions or emit empty scripts, silent MP4s, or dummy success logs. Raise explicit errors and fail the job cleanly.
5. **Cross-platform developer scripts:** Keep Python/Node helper scripts OS-agnostic (`pathlib.Path`, UTF-8 explicit file reads/writes for Devanagari) so local checks work across Windows/Linux/macOS while CI targets `ubuntu-24.04`.

## 2. Locked Technology Stack

- **CI / Compute:** GitHub Actions, pinned `runs-on: ubuntu-24.04` (public repo: 4 vCPU, 16 GB RAM, 10 GB cache).
- **Language / Orchestration:** Python 3.12+, LangGraph, Pydantic v2, `httpx` / LiteLLM (free-only routing).
- **Database / State:** Supabase Cloud Free (Postgres + optional Phase 2 temp Storage). Always add explicit `GRANT` statements alongside RLS (required since Oct 30, 2026). Use a real table query (`SELECT id FROM public.sources LIMIT 1;`) for keep-alive pings.
- **Video Engine:** **HyperFrames** (Apache 2.0, plain HTML/CSS/GSAP — no React/Remotion). Use Node.js 22+ and `"type": "module"` in `video_engine/package.json`.
- **System Media Deps (CI):** `ffmpeg`, `espeak-ng`, `fonts-noto-core`, `fontconfig` (run `fc-cache -f`).
- **TTS Engine:** Pluggable `TTSProvider` interface defaulting to **Kokoro-82M ONNX** (`kokoro-v1.0.onnx` + `voices-v1.0.bin`, cached in `~/.cache/clipledger/models`) with `espeak-ng`/`misaki` Hindi G2P (`lang="hi"`). Include a clean stub/adapter for **Piper `hi_IN`** voices for later A/B testing (flag GPL-3.0 engine + per-voice `MODEL_CARD` license check).
- **Word Timing:** Groq `whisper-large-v3` (`response_format="verbose_json"`, `timestamp_granularities=["word"]`, `language="hi"`), fallback `whisper-large-v3-turbo`. Never install PyTorch/WhisperX in CI.
- **Publishing:** YouTube Data API v3 + Telegram Bot API (Phase 1 Reels relay). Keep Instagram Graph API as a clean Phase 2 stub.

## 3. API & Late-2026 Guardrails

- **Groq Free Limits (effective Dec 14, 2026):**
  - Chat (`openai/gpt-oss-120b`, `openai/gpt-oss-20b`, `qwen/qwen3.8-27b`): `10 RPM`, `100 RPD`, `8,000 TPM`, `200,000 TPD` per model.
  - Whisper (`whisper-large-v3`, `whisper-large-v3-turbo`): `10 RPM`, `100 RPD`, `1,800 s/hr`, `7,200 s/day`, `25 MB` max file.
  - Daily reset: `00:00 UTC` (`05:30 AM IST`).
  - Always enforce a **>= 65-second cooldown** before retrying the same Groq model (sliding 60s window for 8K TPM).
  - Always send an explicit `User-Agent` header on every Groq, Wikimedia, and RSS HTTP request.
  - Set `reasoningFormat: "hidden"` where supported, **and** regex-strip `<think>...</think>` or leaked reasoning tags before saving or rendering copy.
  - Enforce `300s` idle timeout on LLM calls and track token counts in Supabase `token_usage` (Groq does not emit a TPD header).
- **Google AI Studio (`gemini-3.5-flash-lite` / `gemini-3.8-flash`):** Public web content only (unpaid tier improves Google products outside EU/UK/EEA). Do not send secrets or private user data.
- **Cloudflare Workers AI:** Do **not** use deprecated `@cf/myshell-ai/melotts` or SDXL (retired Nov 20, 2026). Optional fallback budget: `10,000 Neurons/day`.
- **OpenRouter:** Only `:free` model IDs; treat as rotating emergency backup (`20 RPM`, `50 RPD` shared across free IDs).
- **YouTube Transcript Ingestion:** Do **not** call unofficial `youtube-transcript-api` from GitHub Actions (`RequestBlocked` / `IpBlocked` on cloud IPs). Accept YouTube tutorials exclusively via pasted transcripts / `.vtt` submitted through `.github/ISSUE_TEMPLATE/submit_tutorial.yml`.
- **Web Scraping & Policy:** Respect `robots.txt`, rate limits, and source licenses. Wikipedia REST API requires descriptive `WIKI_USER_AGENT` with contact info. Do not bulk-scrape GeeksforGeeks — accept single-URL, attribution-backed reference intake only.
- **Originality & Anti-Spam:** Python n-gram overlap guard blocks `>= 8` verbatim consecutive words copied from ingested sources. Cross-model audit uses a different model family (`qwen/qwen3.8-27b` auditing `openai/gpt-oss-120b`).

## 4. HyperFrames & Hindi Typography Rules

1. Root container declares `data-composition-id`, `data-width="1080"`, `data-height="1920"`, `data-fps="30"`.
2. Timed clips declare `data-start`, `data-duration`, and `data-track-index`.
3. **Never animate `opacity` or `transform` directly on an element carrying `data-start`.** Always wrap animated markup in an inner child element and tween the inner child.
4. Register GSAP timelines synchronously on `window.__timelines`. No `Math.random()`, `Date.now()`, infinite repeats, or manual `.play()` / `.pause()` calls.
5. Style every visual attribute (colors, fonts, sizes, padding, background) via CSS custom properties loaded from `config/theme.json` (copied from `config/theme.example.json` if missing) so visual experiments require no template rewrites.
6. Typography stack: `'Noto Sans Devanagari'` for Hindi prose + `'JetBrains Mono', monospace` for English code blocks. Keep UTF-8 encoding everywhere.
7. Default final render flags (verify exact flags via `npx hyperframes render --help` first): `--fps 30 --quality looks --chroma-subsampling 444`.
8. Run `npx hyperframes lint` (and `npx hyperframes check --json` where supported) during verification.

## 5. Hindi Audio & Caption Alignment Rules

- Always separate **`tts_text`** (Devanagari Hindi with tech terms/operators spelled phonetically for natural speech, e.g., `"ओ ऑफ एन"` or `"नॉट इक्वल टू"`) from **`display_text`** (clean Devanagari + exact English code identifiers like `O(n)`, `!=`, `async/await`).
- Align Groq Whisper `verbose_json` word timestamps sequentially back onto approved `display_text` tokens (with proportional interpolation if token counts drift slightly) so on-screen captions show crisp code terminology rather than phonetic transliterations.
- Normalize rendered audio loudness with FFmpeg (`loudnorm` targeting `-14 LUFS`) and verify output MP4 via `ffprobe`: file exists, size `> 500 KB`, duration `24–38s`, valid video + non-silent audio stream.

## 6. Workflow Modes & Safety Defaults

- Support `DRY_RUN=true` in both `scripts/run_ingest.py` and `scripts/run_render.py`:
  - In `run_ingest.py`, `DRY_RUN=true` skips Supabase writes and uses a local fixture source when API keys are absent.
  - In `run_render.py`, `DRY_RUN=true` renders the MP4 + `.srt` + cover PNG from a fixture `approved.json` and skips YouTube/Telegram network uploads so CI render proof succeeds before OAuth secrets are configured.
- Persist idempotency keys (`sha256(slug + ":" + channel)`) in `publish_log` before marking a channel done so retries do not double-post.
- Commit daily/PR files under `episodes/<slug>/` cleanly so default-branch merges prevent GitHub's 60-day schedule auto-disable.

## 7. Build Order & Verification Protocol

Execute strictly in phases and verify each phase before advancing:

1. **Phase 0 — Verification & Repo Skeleton:** Inspect workspace, check installed CLIs (`python`, `node`, `npm`, `git`, `gh`), verify current package APIs (`hyperframes`, `kokoro-onnx`, `misaki`, `langgraph`, `litellm`, `supabase`), and scaffold the directory tree + `.env.example` + `config/*` + `supabase/migrations/001_init.sql`.
2. **Phase 1 — Render Proof (Highest Risk First):** Build `src/models.py`, `config/theme.example.json`, the 5 HyperFrames scene templates + `base.html`, `scripts/download_models.py`, `src/media/*`, fixture `episodes/sample-dry-run/approved.json`, `scripts/run_render.py`, and `.github/workflows/render_and_publish.yml` (supporting `DRY_RUN`).
3. **Phase 2 — Drafting Pipeline & PR Gate:** Build `src/db.py`, `src/llm_router.py`, `src/ingest/*`, `src/agents/*`, `.github/ISSUE_TEMPLATE/submit_tutorial.yml`, `scripts/run_ingest.py`, and `.github/workflows/ingest_and_draft.yml`.
4. **Phase 3 — Publishing & Tests:** Build `src/publish/*` (YouTube Data API v3, Telegram Bot API, Phase 2 IG stub) and `tests/` covering Pydantic validation, n-gram overlap detection, reasoning-tag stripping, Groq cooldown logic, caption token alignment, and idempotency hashing.
5. **Phase 4 — Documentation & Hand-off:** Run all offline static checks (`pytest`, Python compile/syntax, `npx hyperframes lint` if installed), ensure no secrets are staged, and output a single compact **Human-Only Actions Checklist** listing exact browser tasks/secrets the user must complete.

## 8. When to Pause

Do **not** ask for permission to create files, write code, or run read-only checks/tests. Pause and ask only if:
- A required upstream package name, CLI flag, or API contract contradicts `PROJECT.md` and needs a design decision.
- An action would mutate external accounts/remote repos, push secrets, or upload real content to YouTube/Telegram.