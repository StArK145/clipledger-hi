"""Workflow A entrypoint: Keep-alive -> Ingest -> LangGraph Draft -> pending_bundle.json + REVIEW.md."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.agents.graph import build_draft_graph
from src.config import EPISODES_DIR, get_settings
from src.db import SupabaseLedger
from src.ingest.router import select_and_ingest
from src.models import ApprovedBundle, PendingBundle


def render_review_markdown(bundle: PendingBundle) -> str:
    lines = [
        f"# Review Draft Series: `{bundle.series_id}`",
        "",
        f"- **Generated At:** {bundle.generated_at}",
        f"- **Source:** [{bundle.claim_ledger.source_title}]({bundle.claim_ledger.source_url})",
        f"- **License:** {bundle.claim_ledger.license_name}",
        f"- **Attribution:** {bundle.claim_ledger.attribution_line}",
        "",
        "## ClaimLedger",
        "",
    ]
    for c in bundle.claim_ledger.claims:
        lines.append(f"- **`{c.claim_id}`**: {c.claim}  \n  > _{c.exact_quote}_")

    lines.extend(["", "## Drafted Episodes (3 × ~30s)", ""])
    for ep in bundle.episodes:
        audit = bundle.audits.get(ep.slug)
        verdict = audit.verdict if audit else "unknown"
        overlap = audit.max_ngram_overlap if audit else 0
        lines.extend(
            [
                f"### Part {ep.part_number}: `{ep.slug}` (`{verdict}`, max n-gram overlap: {overlap})",
                f"- **Title (HI):** {ep.title_hi}",
                f"- **Hook:** {ep.hook_line}",
                "",
                "| Line | `display_text` | `tts_text` | Claims |",
                "| :--- | :--- | :--- | :--- |",
            ]
        )
        for ln in ep.lines:
            refs = ", ".join(ln.claim_refs)
            lines.append(f"| {ln.line_id} | {ln.display_text} | {ln.tts_text} | {refs} |")
        if ep.code_snippet:
            lines.extend(["", f"```{ep.code_lang or 'text'}\n{ep.code_snippet}\n```"])
        lines.append("")

    lines.extend(
        [
            "## How to Approve",
            "1. Review facts against `ClaimLedger` quotes above.",
            "2. For each episode you want to publish, copy/edit it into `episodes/<slug>/approved.json`.",
            "3. Merge this PR into `main` to trigger Workflow B (`render_and_publish.yml`).",
        ]
    )
    return "\n".join(lines) + "\n"


def run_ingest_pipeline(
    issue_body: str | None = None,
    topic: str | None = None,
    dry_run: bool = False,
) -> Path:
    settings = get_settings()
    effective_dry_run = dry_run or settings.dry_run
    ledger = SupabaseLedger.from_settings(settings)

    # Keep Supabase Free project active
    ledger.keep_alive()

    source = select_and_ingest(ledger=ledger, issue_body=issue_body, topic=topic, dry_run=effective_dry_run)
    source_id = ledger.upsert_source(
        source_type=source.source_type,
        source_url=source.source_url,
        title=source.title,
        license_name=source.license_name,
        attribution=source.attribution,
    )

    graph = build_draft_graph()
    state = graph.invoke({"source": source, "dry_run": effective_dry_run})
    bundle: PendingBundle = state["bundle"]

    out_dir = EPISODES_DIR / bundle.series_id
    out_dir.mkdir(parents=True, exist_ok=True)
    pending_path = out_dir / "pending_bundle.json"
    pending_path.write_text(bundle.model_dump_json(indent=2), encoding="utf-8")

    review_path = out_dir / "REVIEW.md"
    review_path.write_text(render_review_markdown(bundle), encoding="utf-8")

    # Also write ready-to-edit candidate approved.example.json per part
    for ep in bundle.episodes:
        ep_dir = EPISODES_DIR / ep.slug
        ep_dir.mkdir(parents=True, exist_ok=True)
        approved_candidate = ApprovedBundle(
            claim_ledger=bundle.claim_ledger,
            episode=ep,
        )
        (ep_dir / "candidate_approved.json").write_text(
            approved_candidate.model_dump_json(indent=2),
            encoding="utf-8",
        )
        audit = bundle.audits.get(ep.slug)
        ledger.save_episode_draft(
            source_id=source_id,
            slug=ep.slug,
            series_id=bundle.series_id,
            part_number=ep.part_number,
            script_json=ep.model_dump(),
            audit_json=audit.model_dump() if audit else {},
        )

    ledger.save_claim_ledger(
        source_id=source_id,
        claims_json=bundle.claim_ledger.model_dump(),
        model_used="langgraph-draft-pipeline",
    )
    print(f"[ingest] Draft bundle written to {pending_path}")
    return pending_path


def main() -> int:
    parser = argparse.ArgumentParser(description="Run ClipLedger-HI ingest and drafting pipeline.")
    parser.add_argument("--topic", default=None, help="Optional Wikipedia topic override.")
    parser.add_argument("--issue-body-file", default=None, help="Optional path to GitHub issue body markdown.")
    parser.add_argument("--dry-run", action="store_true", help="Skip external APIs/Supabase when keys are absent.")
    args = parser.parse_args()

    issue_body: str | None = None
    if args.issue_body_file:
        issue_body = Path(args.issue_body_file).read_text(encoding="utf-8")
    elif os.getenv("ISSUE_BODY"):
        issue_body = os.getenv("ISSUE_BODY")

    run_ingest_pipeline(issue_body=issue_body, topic=args.topic, dry_run=args.dry_run)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
