# PROJECT.md — ClipLedger-HI Technical Specification

## 1. Summary & Locked Decisions

**ClipLedger-HI** is a `$0/month`, no-card, cloud-only multi-agent publishing pipeline running on **GitHub Actions (`ubuntu-24.04`)**. It turns one verifiable coding source (official docs, Wikipedia REST API, GitHub Releases, attribution-backed single article URL, or pasted YouTube transcript via GitHub Issue) into a serialized package of **3 × ~30-second vertical (1080×1920) Hindi animated explainer Shorts/Reels**, gated by a **GitHub PR review** before cloud rendering and publishing.

| Decision Area | Locked Choice | Notes / Late-2026 Adjustment |
| :--- | :--- | :--- |
| **Repository & Compute** | Public GitHub repo (`ubuntu-24.04`) | 4 vCPU, 16 GB RAM, unlimited standard minutes, 10 GB cache; pin `ubuntu-24.04` while `ubuntu-latest` transitions to 26.04 LTS |
| **Approval Gate** | GitHub PR merge | No `pull_request_target` (blocked on public repos Dec 2, 2026); Workflow B runs on `push` to `main` touching `episodes/**/approved.json` |
| **Video Engine** | **HyperFrames** (Apache 2.0) | Pure HTML/CSS/GSAP (`1080×1920`, `30 fps`); install `fonts-noto-core` for Noto Sans Devanagari shaping |
| **Language & Voice** | Hindi (Devanagari + English code terms) | Pluggable TTS: **Kokoro-82M ONNX** default (`hf_alpha`, `hf_beta`, `hm_omega`, `hm_psi` — graded C in Kokoro voice list); **Piper `hi_IN`** optional adapter for A/B testing |
| **Niche & Sources** | Non-YMYL coding tutorials | Primary: Wikipedia (`CC BY-SA 4.0`), MDN (`CC BY-SA 2.5`), Python Docs (`PSF`/`0BSD`), GitHub Releases. Secondary: pasted YouTube transcripts (Issue form) & single-URL articles (respect `robots.txt` + attribution) |
| **Publishing** | YouTube Shorts + Telegram (Phase 1 IG) | YouTube Data API v3 (unverified apps not restricted to private mode since Nov 2, 2026; Shorts custom thumbnails Nov 3, 2026). Instagram Graph API stubbed for Phase 2 |
| **Visual Styling** | Deferred to experiments | Stored in `config/theme.json` CSS tokens; no hardcoded colors/fonts inside scene templates |

## 2. Two-Workflow Serverless Architecture

Never keep a CI job blocked waiting for human approval. Two short workflows communicate via **GitHub PRs** and **Supabase**:

1. **Workflow A — `ingest_and_draft.yml`** (`00:30 UTC` / `06:00 AM IST` cron, `issues` labeled `ready-to-draft`, or `workflow_dispatch`):
   - Keep-alive query on Supabase (`SELECT id FROM public.sources LIMIT 1;`).
   - Step 0: Deterministic ingest + SHA-256 URL dedupe (`sources`).
   - Node 1 (`gemini-3.5-flash-lite`): Extract `ClaimLedger` + 3-part plan (public data only).
   - Node 2 (`openai/gpt-oss-120b`, `strict: true`): Draft 3 standalone ~30s Hindi scripts (`EpisodeScript` × 3).
   - Node 3 (Python n-gram check + `qwen/qwen3.8-27b`): Block `>= 8` verbatim word overlap; cross-model fact audit (`AuditResult`).
   - Save `episodes/<series-slug>/pending_bundle.json` + human-readable `REVIEW.md`, commit on branch `draft/<run_id>`, open PR, and ping Telegram. Exit immediately.
2. **Human Gate (~2–5 min on GitHub web/mobile):**
   - Review facts against `ClaimLedger` quotes, edit Hindi phrasing or `display_text` if needed, copy/rename approved episode files to `episodes/<slug>/approved.json`, and **Merge** into `main`.
3. **Workflow B — `render_and_publish.yml`** (`push` to `main` on `episodes/**/approved.json`, or `workflow_dispatch` with `episode_slug` + `dry_run`):
   - Restore npm/pip caches + Kokoro-82M ONNX weights cache (`~/.cache/clipledger/models`).
   - Node 4a: Synthesize WAV narration (`tts_kokoro.py` or `tts_piper.py`) + Groq `whisper-large-v3` word timestamps + token alignment back to `display_text`.
   - Node 4b (`openai/gpt-oss-20b`, `strict: true`): Map approved script + real word timestamps onto valid scene enum (`SceneSpec`).
   - Node 5: Compose HyperFrames HTML from `video_engine/templates/` + `config/theme.json`, run `lint`/`check`/`render`, mux `-14 LUFS` audio with FFmpeg, export `.srt` + cover PNG, run `ffprobe` QA.
   - Node 6 (skipped when `DRY_RUN=true`): Upload to YouTube Data API v3 (`videos.insert`, `captions.insert`, `thumbnails.set`, `playlistItems.insert`) and send Reel MP4 + cover + caption to Telegram. Record `publish_log` idempotency keys and delete `video_engine/build/*` in `if: always()`.

## 3. Repository Folder Tree

```text
clipledger-hi/
├── AGENT.md
├── PROJECT.md
├── README.md
├── .env.example
├── .gitignore
├── requirements.txt
├── .github/
│   ├── ISSUE_TEMPLATE/
│   │   └── submit_tutorial.yml
│   └── workflows/
│       ├── ingest_and_draft.yml
│       └── render_and_publish.yml
├── supabase/
│   └── migrations/
│       └── 001_init.sql
├── config/
│   ├── sources.yaml
│   ├── models.yaml
│   └── theme.example.json
├── src/
│   ├── __init__.py
│   ├── config.py                     # Settings loader (env + YAML + theme.json fallback)
│   ├── models.py                     # Pydantic v2 contracts
│   ├── db.py                         # Supabase client, keep-alive, idempotency, token ledger
│   ├── llm_router.py                 # Free-only router, 65s Groq cooldown, tag stripper, User-Agent
│   ├── ingest/
│   │   ├── __init__.py
│   │   ├── router.py
│   │   ├── wikipedia.py
│   │   ├── official_docs.py
│   │   ├── web_article.py
│   │   └── issue_intake.py
│   ├── agents/
│   │   ├── __init__.py
│   │   ├── graph.py
│   │   ├── planner.py
│   │   ├── scriptwriter.py
│   │   ├── auditor.py
│   │   └── choreographer.py
│   ├── media/
│   │   ├── __init__.py
│   │   ├── tts_base.py
│   │   ├── tts_kokoro.py
│   │   ├── tts_piper.py
│   │   ├── aligner.py
│   │   ├── composer.py
│   │   ├── render.py
│   │   └── captions.py
│   └── publish/
│       ├── __init__.py
│       ├── youtube.py
│       ├── telegram.py
│       └── instagram.py              # Phase 2 stub
├── video_engine/
│   ├── package.json                  # "type": "module", hyperframes + gsap
│   ├── assets/
│   │   └── fonts/                    # Optional bundled fonts (e.g., JetBrains Mono)
│   ├── templates/
│   │   ├── base.html
│   │   └── scenes/
│   │       ├── hook_title.html
│   │       ├── concept_card.html
│   │       ├── code_diff.html
│   │       ├── flow_diagram.html
│   │       └── stat_compare.html
│   └── build/                        # Gitignored ephemeral build outputs
├── episodes/
│   ├── .gitkeep
│   └── sample-dry-run/
│       └── approved.json             # Built-in Phase 1 fixture for DRY_RUN render proof
├── scripts/
│   ├── __init__.py
│   ├── download_models.py
│   ├── run_ingest.py
│   └── run_render.py
└── tests/
    ├── test_models.py
    ├── test_auditor_ngram.py
    ├── test_llm_router.py
    ├── test_aligner.py
    └── test_idempotency.py
```

## 4. Supabase SQL Schema (`supabase/migrations/001_init.sql`)

```sql
CREATE TABLE public.sources (
    id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    source_type     text NOT NULL CHECK (source_type IN ('wikipedia', 'official_doc', 'web_article', 'youtube_manual')),
    source_url      text NOT NULL,
    url_hash        text NOT NULL UNIQUE,
    title           text NOT NULL,
    license_name    text NOT NULL,
    attribution     text NOT NULL,
    status          text NOT NULL DEFAULT 'INGESTED' CHECK (status IN ('INGESTED', 'DRAFTED', 'SKIPPED', 'FAILED')),
    fetched_at      timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE public.claim_ledgers (
    id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    source_id       uuid NOT NULL REFERENCES public.sources(id) ON DELETE CASCADE,
    claims_json     jsonb NOT NULL,
    model_used      text NOT NULL,
    created_at      timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE public.episodes (
    id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    source_id       uuid NOT NULL REFERENCES public.sources(id) ON DELETE CASCADE,
    slug            text NOT NULL UNIQUE,
    series_id       text NOT NULL,
    part_number     smallint NOT NULL CHECK (part_number BETWEEN 1 AND 3),
    status          text NOT NULL DEFAULT 'PENDING_REVIEW'
                    CHECK (status IN ('PENDING_REVIEW', 'APPROVED', 'RENDERED', 'PUBLISHED', 'FAILED', 'REJECTED')),
    script_json     jsonb,
    audit_json      jsonb,
    pr_number       integer,
    approved_at     timestamptz,
    created_at      timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE public.publish_log (
    id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    episode_id      uuid NOT NULL REFERENCES public.episodes(id) ON DELETE CASCADE,
    channel         text NOT NULL CHECK (channel IN ('youtube', 'telegram_ig', 'instagram_api')),
    idempotency_key text NOT NULL UNIQUE,
    external_id     text,
    status          text NOT NULL CHECK (status IN ('SUCCESS', 'FAILED')),
    error_message   text,
    published_at    timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE public.token_usage (
    id              bigserial PRIMARY KEY,
    provider        text NOT NULL,
    model_id        text NOT NULL,
    input_tokens    integer NOT NULL DEFAULT 0,
    output_tokens   integer NOT NULL DEFAULT 0,
    audio_seconds   real NOT NULL DEFAULT 0,
    run_id          text,
    recorded_at     timestamptz NOT NULL DEFAULT now()
);

ALTER TABLE public.sources       ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.claim_ledgers ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.episodes      ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.publish_log   ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.token_usage   ENABLE ROW LEVEL SECURITY;

-- Explicit grants required for Supabase Data API tables created after Oct 30, 2026
GRANT USAGE ON SCHEMA public TO service_role;
GRANT SELECT, INSERT, UPDATE, DELETE ON
    public.sources,
    public.claim_ledgers,
    public.episodes,
    public.publish_log,
    public.token_usage
TO service_role;
GRANT USAGE, SELECT ON SEQUENCE public.token_usage_id_seq TO service_role;
```

- **Keep-alive query:** `SELECT id FROM public.sources LIMIT 1;` (avoid dummy `SELECT 1` RPC calls).
- **Phase 2 IG staging bucket:** Create a public-read temp bucket `reel-staging` (`50 MB/file` limit on Free tier), upload compressed MP4 (`~5–10 MB`), pass HTTPS URL to Instagram Graph API, and delete inside `if: always()`.

## 5. Pydantic v2 Data Contracts (`src/models.py`)

```python
from typing import Literal, Optional
from pydantic import BaseModel, Field

class Claim(BaseModel):
    claim_id: str
    claim: str
    exact_quote: str
    url: str
    published_or_checked_date: str

class ClaimLedger(BaseModel):
    source_url: str
    source_title: str
    license_name: str
    attribution_line: str
    claims: list[Claim] = Field(min_length=3, max_length=15)

class SpokenLine(BaseModel):
    line_id: int
    tts_text: str = Field(description="Devanagari Hindi with phonetic tech terms for TTS")
    display_text: str = Field(description="Devanagari Hindi preserving exact English code tokens")
    claim_refs: list[str] = Field(min_length=1)

class EpisodeScript(BaseModel):
    slug: str
    series_id: str
    part_number: Literal[1, 2, 3]
    title_hi: str = Field(max_length=95)
    description_summary_hi: str
    hook_line: str
    lines: list[SpokenLine] = Field(min_length=3, max_length=7)
    code_snippet: Optional[str] = Field(default=None, max_length=260)
    code_lang: Optional[Literal["python", "javascript", "sql", "bash", "json"]] = None
    source_badge: str
    youtube_tags: list[str] = Field(default_factory=list, max_length=8)
    estimated_words: int = Field(ge=45, le=95)

class AuditResult(BaseModel):
    verdict: Literal["human_review", "revise", "abort"]
    max_ngram_overlap: int
    unsupported_claims: list[str] = Field(default_factory=list)
    ymyl_risk: bool = False
    hinglish_readability_notes: list[str] = Field(default_factory=list)

class PendingBundle(BaseModel):
    series_id: str
    generated_at: str
    claim_ledger: ClaimLedger
    episodes: list[EpisodeScript] = Field(min_length=1, max_length=3)
    audits: dict[str, AuditResult]

class ApprovedBundle(BaseModel):
    schema_version: Literal["1.0"] = "1.0"
    approved_by: Optional[str] = None
    voice_provider: Literal["kokoro", "piper"] = "kokoro"
    voice_id: str = "hf_alpha"
    playlist_title: Optional[str] = None
    claim_ledger: ClaimLedger
    episode: EpisodeScript

class WordTimestamp(BaseModel):
    word: str
    start_ms: int = Field(ge=0)
    end_ms: int = Field(gt=0)

class SceneBlock(BaseModel):
    scene_id: str
    template: Literal["hook_title", "concept_card", "code_diff", "flow_diagram", "stat_compare"]
    start_ms: int = Field(ge=0)
    duration_ms: int = Field(ge=1500, le=18000)
    heading: str
    subtext: Optional[str] = None
    items: list[str] = Field(default_factory=list, max_length=4)
    code_before: Optional[str] = None
    code_after: Optional[str] = None
    bar_values: list[dict[str, str | float]] = Field(default_factory=list, max_length=4)
    highlight_words: list[str] = Field(default_factory=list, max_length=6)

class SceneSpec(BaseModel):
    slug: str
    total_duration_ms: int = Field(ge=24000, le=38000)
    fps: Literal[30] = 30
    width: Literal[1080] = 1080
    height: Literal[1920] = 1920
    source_badge: str
    scenes: list[SceneBlock] = Field(min_length=3, max_length=6)
    captions: list[WordTimestamp]
```

## 6. Configuration Files

### `config/models.yaml`

```yaml
roles:
  planner:
    primary: gemini/gemini-3.5-flash-lite       # Public data only (improves Google products)
    fallbacks:
      - groq/openai/gpt-oss-120b                # Chunked < 5,000 tokens only
      - openrouter/free                         # Replace with active :free ID checked in console
  scriptwriter:
    primary: groq/openai/gpt-oss-120b           # strict: true JSON schema
    fallbacks:
      - groq/qwen/qwen3.8-27b
  auditor:
    primary: groq/qwen/qwen3.8-27b              # Different family from scriptwriter
    fallbacks:
      - gemini/gemini-3.8-flash
  choreographer:
    primary: groq/openai/gpt-oss-20b            # strict: true JSON -> SceneSpec
    fallbacks:
      - cloudflare/@cf/openai/gpt-oss-20b
  asr_timestamps:
    primary: groq/whisper-large-v3              # Multilingual (Hindi) word timestamps
    fallbacks:
      - groq/whisper-large-v3-turbo

guardrails:
  groq_same_model_cooldown_sec: 65
  llm_idle_timeout_sec: 300
  strip_reasoning_tags: true
  max_ngram_overlap: 8
  allow_paid_fallbacks: false
```

### `config/sources.yaml` (Starter Seed Pack)

```yaml
wikipedia_topics:
  license: "CC BY-SA 4.0"
  items:
    - "Binary_search_algorithm"
    - "Hash_table"
    - "Recursion_(computer_science)"
    - "REST"
    - "B-tree"

official_feeds:
  - name: "Python Docs / What's New"
    url: "[https://docs.python.org/3/whatsnew/index.html](https://docs.python.org/3/whatsnew/index.html)"
    license: "PSF / 0BSD"
    type: "official_doc"
  - name: "MDN Web Docs — JavaScript"
    url: "[https://developer.mozilla.org/en-US/docs/Web/JavaScript](https://developer.mozilla.org/en-US/docs/Web/JavaScript)"
    license: "CC BY-SA 2.5"
    type: "official_doc"
  - name: "CPython Releases"
    url: "[https://github.com/python/cpython/releases.atom](https://github.com/python/cpython/releases.atom)"
    license: "PSF"
    type: "official_doc"

single_url_article_policy:
  respect_robots_txt: true
  rate_limit_sec: 5
  allow_bulk_crawl: false
  attribution_required: true
```

### `config/theme.example.json` (Swappable Visual Tokens)

```json
{
  "name": "starter-dark-dev",
  "palette": {
    "bg_primary": "#0D1117",
    "bg_surface": "#161B22",
    "text_primary": "#F0F6FC",
    "text_muted": "#9CA3AF",
    "accent_primary": "#38BDF8",
    "accent_secondary": "#22C55E",
    "accent_warn": "#F59E0B",
    "border": "#30363D"
  },
  "typography": {
    "font_hindi": "'Noto Sans Devanagari', sans-serif",
    "font_code": "'JetBrains Mono', monospace",
    "title_px": 74,
    "body_px": 46,
    "code_px": 34,
    "caption_px": 50
  },
  "layout": {
    "safe_margin_x": 72,
    "safe_top": 180,
    "safe_bottom": 340,
    "corner_radius": 24
  },
  "audio": {
    "voice_provider": "kokoro",
    "voice_id": "hf_alpha",
    "target_lufs": -14
  }
}
```

## 7. Scene Templates (`video_engine/templates/`)

- `base.html`: `1080×1920` root shell (`data-composition-id`, `data-fps="30"`), CSS custom properties injected from `config/theme.json`, safe-zone guides for Shorts/Reels UI overlays, persistent bottom source badge, and synchronized word-highlight caption track.
- `scenes/hook_title.html`: 0–3s hook headline + subtle progress/part pill (`Part 1/3`).
- `scenes/concept_card.html`: Core term + 1-line Hindi visual analogy + up to 4 crisp bullet tokens.
- `scenes/code_diff.html`: Syntax-highlighted before/after snippet block (`code_before` vs `code_after`).
- `scenes/flow_diagram.html`: 3–4 step vertical or stacked node-and-arrow execution trace.
- `scenes/stat_compare.html`: Animated bar comparison (e.g., `O(n)` vs `O(log n)`) + source label.

## 8. Daily Free-Tier Quota Budget (1 Source → 3 × 30s Hindi Videos)

| Resource | Est. Daily Usage (w/ 1 Retry) | Verified Dec 2026 Free Ceiling | Approx. % Used | Reset / Notes |
| :--- | :--- | :--- | :--- | :--- |
| **GitHub Actions (Public)** | ~2–3 min (A) + ~6–12 min (B) | Unlimited (4 vCPU / 16 GB) | — | Commit PR merges prevent 60-day schedule stop |
| **Groq Chat (3 models combined)** | ~9 calls, ~21K tokens | 300 RPD / 600K TPD (100 RPD / 200K TPD / 8K TPM each) | ~3–4% | Resets `00:00 UTC` (`05:30 AM IST`); `>= 65s` retry gap |
| **Groq Whisper (`large-v3`)** | 3 calls, ~90 audio sec | 100 RPD / 1,800 s/hr / 7,200 s/day | ~1.3% ASD / 3% RPD | `verbose_json` word timestamps; `25 MB` max |
| **Google `gemini-3.5-flash-lite`** | 1 call, ~14K tokens | Project bucket (community est. ~5–15 RPM, up to ~1,500 RPD) | ~<1% | Public docs only; resets midnight PT |
| **Cloudflare Workers AI (Optional)** | Fallback only | 10,000 Neurons/day | ~0–2% | Skip deprecated MeloTTS & SDXL (Nov 20, 2026) |
| **YouTube Data API v3** | 1–3 uploads + captions/thumb/playlist | 100 `videos.insert`/day; 10K general units/day | ~1–3% uploads / ~5–15% units | `thumbnails.set=50`, `playlistItems.insert=50`, `captions.insert=400` |
| **Supabase Free** | Keep-alive + metadata rows | 500 MB DB / 1 GB Storage / 5 GB uncached egress | ~<5% (Phase 1) | Pauses after ~7 idle days |

## 9. Required GitHub Actions Secrets & Variables

- **Required for live Workflow A:** `GROQ_API_KEY`, `GEMINI_API_KEY`, `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `WIKI_USER_AGENT`
- **Optional for Workflow A:** `OPENROUTER_API_KEY`, `FIRECRAWL_API_KEY`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`
- **Required for live Workflow B:** `GROQ_API_KEY`, `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `YOUTUBE_CLIENT_ID`, `YOUTUBE_CLIENT_SECRET`, `YOUTUBE_REFRESH_TOKEN`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`
- **Phase 2 (IG Graph API):** `IG_USER_ID`, `IG_ACCESS_TOKEN` (60-day token — add Day-50 Telegram reminder)
- **Safe test variable:** `DRY_RUN` (`"true"` skips Supabase/YouTube/Telegram side effects)

## 10. GitHub Issue Intake Template (`.github/ISSUE_TEMPLATE/submit_tutorial.yml`)

Fields:
1. `source_type` dropdown (`youtube_manual`, `web_article`, `official_doc`)
2. `source_url` text input (required)
3. `title` text input (required)
4. `transcript_or_notes` textarea (paste YouTube transcript / `.vtt` for `youtube_manual`)
5. Auto-apply or manual label: `ready-to-draft` triggers Workflow A.

## 11. Build Roadmap & Console Verification Items

- **Phase 0:** Scaffold tree, configs, SQL migration, `.env.example`, verify CLI/packages.
- **Phase 1:** Render proof via `episodes/sample-dry-run/approved.json` + HyperFrames templates + Kokoro-82M ONNX Hindi + Whisper alignment + FFmpeg QA + `render_and_publish.yml` (`DRY_RUN=true`).
- **Phase 2:** Ingest routers + LangGraph drafting pipeline + `ingest_and_draft.yml` + PR creation + Issue intake form.
- **Phase 3:** YouTube Data API v3 uploader + Telegram Reel delivery + `publish_log` idempotency + unit tests.
- **Phase 4 (Experiments):** Compare Kokoro Hindi voices (`hf_alpha`/`hf_beta`/`hm_omega`/`hm_psi`) vs. Piper `hi_IN`; tune `config/theme.json` colors/fonts/pacing; add Instagram Graph API uploader after Meta App Review.
- **Verify in provider consoles:** Live Groq limits (`console.groq.com/settings/limits`), active Google AI Studio free model IDs, live OpenRouter `:free` model IDs, HyperFrames CLI flags (`npx hyperframes --help`), and pinned GitHub Action tags/SHAs.