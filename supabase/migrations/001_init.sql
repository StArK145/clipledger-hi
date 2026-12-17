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
