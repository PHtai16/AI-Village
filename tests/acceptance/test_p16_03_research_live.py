"""Phase 16 / P16.03 Live Business Acceptance: Multi-Domain Research (Real HTTPS Fetch + Live Citations + QA Audit)."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from api.bootstrap import shutdown_application
from core.contracts import new_evidence_id
from core.tools.models import ToolInvocationRequest
from core.runtime import (
    GetArtifactQuery,
    GetQaResultQuery,
    PipelineExecutionRequest,
    SubmitTaskCommand,
)
from tests.acceptance._live_env import (
    LiveScenarioEnv,
    build_live_container,
    log_live_metric,
    now_utc,
    op_auth,
    qa_auth,
    register_ephemeral_worker_with_tools,
    require_live_mark,
    worker_auth,
)

pytestmark = require_live_mark

_SOURCES = [
    {
        "url": "https://www.sqlite.org/wal.html",
        "expected_locator": "Write-Ahead Logging",
        "topic": "SQLite WAL concurrency model",
    },
    {
        "url": "https://docs.python.org/3/library/asyncio-task.html",
        "expected_locator": "TaskGroup",
        "topic": "Python asyncio structured concurrency",
    },
]


def test_p16_03_live_multidomain_research_with_real_sources_and_locators() -> None:
    """P16.03: Fetch live official HTTPS docs via ToolRuntime, synthesize via agy.exe, verify citations independently."""
    env = LiveScenarioEnv("p16_03_research")
    container = build_live_container(env)
    auth = op_auth()
    verifier = qa_auth()

    research_tools = ["tools.research.web_fetch", "tools.research.web_search"]
    register_ephemeral_worker_with_tools(
        container,
        agent_id="marketing.web_researcher",
        department="marketing",
        tool_ids=research_tools,
        skills=["web_research", "technical_synthesis"],
    )

    try:
        sub = container.command_service.submit_task(
            SubmitTaskCommand(
                prompt="Research SQLite WAL mode and Python asyncio TaskGroup using real official docs with URL + section locators.",
                title="P16.03 Multi-Domain Live Research",
                auth_context=auth,
                timestamp=now_utc(),
            )
        )
        task_id = sub.task_id
        w_auth = worker_auth(
            "marketing.web_researcher",
            allowed_tools=research_tools,
            assigned_task_ids=[task_id],
        )

        # Optional live search discovery check (tolerate rate-limits cleanly)
        search_res = container.tool_runtime.invoke(
            ToolInvocationRequest(
                tool_id="tools.research.web_search",
                parameters={"query": "SQLite Write-Ahead Logging official docs", "max_results": 3},
                auth_context=w_auth,
                task_id=task_id,
                timestamp=now_utc(),
            )
        )
        search_count = len(search_res.data.get("results", [])) if search_res.status == "SUCCESS" else 0

        # Mandatory real live HTTPS fetches from two independent authoritative domains
        fetched_docs: list[dict[str, str]] = []
        for src in _SOURCES:
            fetch_res = container.tool_runtime.invoke(
                ToolInvocationRequest(
                    tool_id="tools.research.web_fetch",
                    parameters={"url": src["url"], "mode": "httpx", "max_chars": 25000},
                    auth_context=w_auth,
                    task_id=task_id,
                    timestamp=now_utc(),
                )
            )
            assert fetch_res.status == "SUCCESS", f"Live web_fetch failed for {src['url']}: {fetch_res.error_message}"
            assert fetch_res.untrusted_content is True
            assert fetch_res.data["http_status"] == 200
            assert fetch_res.data["content_trust_level"] == "UNTRUSTED_EXTERNAL_DATA"
            content = str(fetch_res.data["content"])
            assert src["expected_locator"] in content, f"Locator {src['expected_locator']} missing in live page"
            loc_idx = content.find(src["expected_locator"])
            import re as _re

            raw_slice = content[max(0, loc_idx - 120) : loc_idx + 450]
            clean_excerpt = _re.sub(r"\s+", " ", _re.sub(r"<[^>]+>", " ", raw_slice)).strip()[:320]
            fetched_docs.append(
                {
                    "url": src["url"],
                    "final_url": str(fetch_res.data["final_url"]),
                    "retrieved_at": str(fetch_res.data["retrieved_at"]),
                    "content_sha256": str(fetch_res.data["content_sha256"]),
                    "expected_locator": src["expected_locator"],
                    "excerpt": clean_excerpt,
                }
            )

        out_rel = f"workspace/{task_id}/outputs/research_report.md"
        synthesis_prompt = (
            "Write a short technical Markdown report citing BOTH URLs and locators below:\n"
            + "\n".join(
                f"- {d['final_url']} (Locator: {d['expected_locator']}): {d['excerpt']}"
                for d in fetched_docs
            )
        )[:1600]
        pipe_res = container.coordinator.execute_pipeline(
            PipelineExecutionRequest(
                task_id=task_id,
                prompt=synthesis_prompt,
                required_outputs=[out_rel],
                acceptance_criteria=[
                    "Cites https://www.sqlite.org/wal.html with Write-Ahead Logging locator",
                    "Cites https://docs.python.org/3/library/asyncio-task.html with TaskGroup locator",
                ],
                auth_context=auth,
                timestamp=now_utc(),
                timeout_seconds=120,
            )
        )
        assert pipe_res.task_status == "COMPLETED"
        assert pipe_res.run_id is not None
        assert pipe_res.artifact_ids

        report_art = container.read_service.get_artifact(
            GetArtifactQuery(artifact_id=pipe_res.artifact_ids[0], auth_context=auth)
        )
        report_text = (env.ws_base / report_art.relative_path).read_text(encoding="utf-8")

        # Independent QA verifies every URL + concrete locator matches the live-fetched evidence
        for d in fetched_docs:
            assert d["url"] in report_text, f"Missing URL citation {d['url']} in delivered report"
            assert d["expected_locator"] in report_text, f"Missing locator {d['expected_locator']} in delivered report"
            container.evidence_vault.record_evidence(
                auth_context=verifier,
                evidence_kind="research_source",
                task_id=task_id,
                run_id=pipe_res.run_id,
                artifact_id=report_art.artifact_id,
                source_url=d["final_url"],
                retrieved_at=datetime.fromisoformat(d["retrieved_at"]).astimezone(timezone.utc),
                untrusted_source=True,
                content_sha256=d["content_sha256"],
                summary=f"Verified live source locator '{d['expected_locator']}' against {d['final_url']}.",
                payload={"locator": d["expected_locator"], "sha256": d["content_sha256"]},
                timestamp=now_utc(),
            )

        qa_ev_id = new_evidence_id()
        qa_ev = container.evidence_vault.record_evidence(
            auth_context=verifier,
            evidence_kind="qa_log",
            task_id=task_id,
            run_id=pipe_res.run_id,
            artifact_id=report_art.artifact_id,
            evidence_id=qa_ev_id,
            summary="Independent QA confirmed all external source URLs and locators match live HTTPS responses.",
            payload={"verified_sources": len(fetched_docs), "search_discovery_count": search_count},
            timestamp=now_utc(),
        )
        qa_bundle = container.read_service.get_qa_result(GetQaResultQuery(task_id=task_id, auth_context=auth))
        assert qa_bundle.overall_verdict == "VERIFIED_PASS"

        log_live_metric(
            "P16.03",
            {
                "task_id": task_id,
                "run_id": pipe_res.run_id,
                "total_tokens": pipe_res.telemetry.total_tokens if pipe_res.telemetry else None,
                "telemetry_status": pipe_res.telemetry.telemetry_status if pipe_res.telemetry else None,
                "report_artifact_id": report_art.artifact_id,
                "report_sha256": report_art.sha256,
                "source_urls": [d["final_url"] for d in fetched_docs],
                "source_hashes": [d["content_sha256"] for d in fetched_docs],
                "search_discovery_count": search_count,
                "qa_evidence_id": qa_ev.evidence_id,
            },
        )
    finally:
        shutdown_application(container)
        env.cleanup()
