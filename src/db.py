"""Supabase Cloud Free persistence, keep-alive, idempotency, and token ledger."""

from __future__ import annotations

import hashlib
from typing import Any, Optional

from src.config import Settings, get_settings


def url_sha256(url: str) -> str:
    return hashlib.sha256(url.strip().encode("utf-8")).hexdigest()


class SupabaseLedger:
    """Thin wrapper over Supabase Python client with explicit dry-run safety."""

    def __init__(self, client: Any | None = None, dry_run: bool = False) -> None:
        self.client = client
        self.dry_run = dry_run

    @classmethod
    def from_settings(cls, settings: Settings | None = None) -> "SupabaseLedger":
        cfg = settings or get_settings()
        if cfg.dry_run or not cfg.supabase_url or not cfg.supabase_service_role_key:
            return cls(client=None, dry_run=True)
        from supabase import create_client

        client = create_client(cfg.supabase_url, cfg.supabase_service_role_key)
        return cls(client=client, dry_run=False)

    def keep_alive(self) -> bool:
        """Run a real table query (`SELECT id FROM public.sources LIMIT 1;`) to prevent 7-day pause."""
        if self.dry_run or self.client is None:
            return True
        self.client.table("sources").select("id").limit(1).execute()
        return True

    def source_exists(self, source_url: str) -> Optional[str]:
        """Return existing source UUID if url_hash is already present."""
        if self.dry_run or self.client is None:
            return None
        h = url_sha256(source_url)
        res = self.client.table("sources").select("id").eq("url_hash", h).limit(1).execute()
        rows = res.data or []
        return rows[0]["id"] if rows else None

    def upsert_source(
        self,
        source_type: str,
        source_url: str,
        title: str,
        license_name: str,
        attribution: str,
        status: str = "INGESTED",
    ) -> str:
        if self.dry_run or self.client is None:
            return f"dry-source-{url_sha256(source_url)[:8]}"
        h = url_sha256(source_url)
        existing = self.source_exists(source_url)
        if existing:
            return existing
        res = (
            self.client.table("sources")
            .insert(
                {
                    "source_type": source_type,
                    "source_url": source_url,
                    "url_hash": h,
                    "title": title,
                    "license_name": license_name,
                    "attribution": attribution,
                    "status": status,
                }
            )
            .execute()
        )
        return res.data[0]["id"]

    def save_claim_ledger(self, source_id: str, claims_json: dict[str, Any], model_used: str) -> str:
        if self.dry_run or self.client is None:
            return "dry-ledger-id"
        res = (
            self.client.table("claim_ledgers")
            .insert(
                {
                    "source_id": source_id,
                    "claims_json": claims_json,
                    "model_used": model_used,
                }
            )
            .execute()
        )
        return res.data[0]["id"]

    def save_episode_draft(
        self,
        source_id: str,
        slug: str,
        series_id: str,
        part_number: int,
        script_json: dict[str, Any],
        audit_json: dict[str, Any],
    ) -> str:
        if self.dry_run or self.client is None:
            return f"dry-ep-{slug}"
        res = (
            self.client.table("episodes")
            .upsert(
                {
                    "source_id": source_id,
                    "slug": slug,
                    "series_id": series_id,
                    "part_number": part_number,
                    "status": "PENDING_REVIEW",
                    "script_json": script_json,
                    "audit_json": audit_json,
                },
                on_conflict="slug",
            )
            .execute()
        )
        return res.data[0]["id"]

    def is_published(self, idempotency_key: str) -> bool:
        if self.dry_run or self.client is None:
            return False
        res = (
            self.client.table("publish_log")
            .select("id,status")
            .eq("idempotency_key", idempotency_key)
            .eq("status", "SUCCESS")
            .limit(1)
            .execute()
        )
        return bool(res.data)

    def record_publish(
        self,
        slug: str,
        channel: str,
        idempotency_key: str,
        external_id: Optional[str],
        status: str,
        error_message: Optional[str] = None,
    ) -> None:
        if self.dry_run or self.client is None:
            return
        ep_res = self.client.table("episodes").select("id").eq("slug", slug).limit(1).execute()
        if not ep_res.data:
            raise RuntimeError(f"Episode slug '{slug}' not found in Supabase episodes table.")
        episode_id = ep_res.data[0]["id"]
        self.client.table("publish_log").upsert(
            {
                "episode_id": episode_id,
                "channel": channel,
                "idempotency_key": idempotency_key,
                "external_id": external_id,
                "status": status,
                "error_message": error_message,
            },
            on_conflict="idempotency_key",
        ).execute()

    def log_token_usage(
        self,
        provider: str,
        model_id: str,
        input_tokens: int = 0,
        output_tokens: int = 0,
        audio_seconds: float = 0.0,
        run_id: Optional[str] = None,
    ) -> None:
        if self.dry_run or self.client is None:
            return
        self.client.table("token_usage").insert(
            {
                "provider": provider,
                "model_id": model_id,
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
                "audio_seconds": audio_seconds,
                "run_id": run_id,
            }
        ).execute()
