"""LangGraph 4-node drafting pipeline: planner -> scriptwriter -> auditor (with 1 revision loop)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, TypedDict

from langgraph.graph import END, StateGraph

from src.agents.auditor import run_auditor
from src.agents.planner import SeriesPlan, run_planner
from src.agents.scriptwriter import run_scriptwriter
from src.config import get_settings
from src.ingest import IngestedSource
from src.llm_router import FreeLLMRouter
from src.models import AuditResult, EpisodeScript, PendingBundle


class DraftGraphState(TypedDict, total=False):
    source: IngestedSource
    dry_run: bool
    plan: SeriesPlan
    episodes: list[EpisodeScript]
    audits: dict[str, AuditResult]
    revision_count: int
    revision_notes: list[str]
    bundle: PendingBundle


def build_draft_graph(router: FreeLLMRouter | None = None):
    llm = router or FreeLLMRouter()
    max_overlap = int(get_settings().models_cfg.get("guardrails", {}).get("max_ngram_overlap", 8))

    def planner_node(state: DraftGraphState) -> dict[str, Any]:
        plan = run_planner(state["source"], llm, dry_run=state.get("dry_run", False))
        return {"plan": plan, "revision_count": 0, "revision_notes": []}

    def scriptwriter_node(state: DraftGraphState) -> dict[str, Any]:
        episodes = run_scriptwriter(
            state["plan"],
            llm,
            revision_notes=state.get("revision_notes"),
            dry_run=state.get("dry_run", False),
        )
        return {"episodes": episodes}

    def auditor_node(state: DraftGraphState) -> dict[str, Any]:
        audits: dict[str, AuditResult] = {}
        notes: list[str] = []
        for ep in state["episodes"]:
            res = run_auditor(
                episode=ep,
                ledger=state["plan"].claim_ledger,
                source_raw_text=state["source"].raw_text,
                router=llm,
                max_ngram_threshold=max_overlap,
                dry_run=state.get("dry_run", False),
            )
            audits[ep.slug] = res
            if res.verdict == "revise":
                notes.extend(res.hinglish_readability_notes)
        return {
            "audits": audits,
            "revision_notes": notes,
            "revision_count": state.get("revision_count", 0) + 1,
        }

    def route_after_audit(state: DraftGraphState) -> str:
        verdicts = {a.verdict for a in state["audits"].values()}
        if "revise" in verdicts and state.get("revision_count", 0) < 2:
            return "scriptwriter"
        return "finalize"

    def finalize_node(state: DraftGraphState) -> dict[str, Any]:
        bundle = PendingBundle(
            series_id=state["plan"].series_id,
            generated_at=datetime.now(timezone.utc).isoformat(),
            claim_ledger=state["plan"].claim_ledger,
            episodes=state["episodes"],
            audits=state["audits"],
        )
        return {"bundle": bundle}

    graph = StateGraph(DraftGraphState)
    graph.add_node("planner", planner_node)
    graph.add_node("scriptwriter", scriptwriter_node)
    graph.add_node("auditor", auditor_node)
    graph.add_node("finalize", finalize_node)

    graph.set_entry_point("planner")
    graph.add_edge("planner", "scriptwriter")
    graph.add_edge("scriptwriter", "auditor")
    graph.add_conditional_edges(
        "auditor",
        route_after_audit,
        {"scriptwriter": "scriptwriter", "finalize": "finalize"},
    )
    graph.add_edge("finalize", END)
    return graph.compile()
