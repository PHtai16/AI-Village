"""CLI runner for Continuous Learning assessments, bounded training waves, and resume."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys
import time
from typing import Any, Sequence

import httpx

from api.bootstrap import ApplicationOverrides, build_application_container, shutdown_application
from api.routes_learning import execute_campaign_task_via_coordinator
from core.governance.models import TrustedAuthContext
from core.learning.models import CampaignLimits
from core.runtime.container_contracts import ApplicationConfig, default_workspace_root

REPO_ROOT = Path(__file__).resolve().parents[1]


def _default_cli_auth() -> TrustedAuthContext:
    return TrustedAuthContext(
        actor_id="operator.cli",
        actor_kind="human_operator",
        auth_source="operator_session",
        authenticated=True,
        allowed_actions=["*"],
        allowed_tools=["*"],
    )


def _default_cli_config() -> ApplicationConfig:
    runtime_dir = Path(os.getenv("AI_VILLAGE_RUNTIME_DIR", str(REPO_ROOT / ".runtime")))
    db_path = Path(os.getenv("AI_VILLAGE_DB_PATH", str(runtime_dir / "ai_village.db")))
    return ApplicationConfig(
        db_path=db_path,
        workspace_root=default_workspace_root(),
        output_root=Path(os.getenv("AI_VILLAGE_OUTPUT_ROOT", str(REPO_ROOT / "output"))),
        managed_temp_root=runtime_dir / "tmp",
        runtime_dir=runtime_dir,
        agents_dir=REPO_ROOT / "agents",
        default_provider_id=os.getenv("AI_VILLAGE_DEFAULT_ENGINE", "antigravity"),
        default_connection_id=os.getenv("AI_VILLAGE_DEFAULT_CONNECTION", "default_antigravity"),
        auto_migrate=True,
        enable_startup_recovery=True,
    )


def _api_request(
    *,
    api_url: str,
    method: str,
    path: str,
    payload: dict[str, Any] | None = None,
    timeout: float = 180.0,
) -> dict[str, Any] | list[Any]:
    url = f"{api_url.rstrip('/')}{path}"
    with httpx.Client(timeout=timeout) as client:
        resp = client.request(method, url, json=payload)
        if resp.status_code >= 400:
            raise RuntimeError(f"HTTP {resp.status_code} on {method} {path}: {resp.text[:500]}")
        return resp.json()


def _wait_campaign_completion(
    *,
    api_url: str,
    campaign_id: str,
    poll_interval: float,
) -> dict[str, Any]:
    """Poll campaign status until background execution completes or pauses."""
    interval = max(0.05, float(poll_interval))
    while True:
        snap = _api_request(
            api_url=api_url,
            method="GET",
            path=f"/api/v1/learning/campaigns/{campaign_id}",
            timeout=30.0,
        )
        assert isinstance(snap, dict)
        status = str((snap.get("campaign") or {}).get("status") or "")
        if status not in {"QUEUED", "RUNNING"}:
            return snap
        time.sleep(interval)


def _wait_task_completion(
    *,
    api_url: str,
    task_id: str,
    poll_interval: float,
) -> dict[str, Any]:
    """Poll task status until multi-department collaboration task finishes."""
    interval = max(0.05, float(poll_interval))
    in_flight = {
        "DRAFT",
        "QUEUED",
        "ASSIGNED",
        "PLANNING",
        "RUNNING",
        "IN_PROGRESS",
        "WAITING_APPROVAL",
        "NEEDS_RECONCILIATION",
    }
    while True:
        snap = _api_request(
            api_url=api_url,
            method="GET",
            path=f"/api/v1/tasks/{task_id}",
            timeout=30.0,
        )
        assert isinstance(snap, dict)
        status = str(snap.get("status") or "")
        if status not in in_flight:
            return snap
        time.sleep(interval)


def build_parser() -> argparse.ArgumentParser:
    """Construct the CLI parser for AI-Village Continuous Learning."""
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument(
        "--api-url",
        default=argparse.SUPPRESS,
        help="Running Mission Control API URL (default: http://127.0.0.1:8000).",
    )
    common.add_argument(
        "--direct",
        action="store_true",
        default=argparse.SUPPRESS,
        help="Operate directly on SQLite container instead of HTTP API.",
    )

    parser = argparse.ArgumentParser(
        prog="python -m api.learning_cli",
        description="Run Continuous Learning capability assessments, training campaigns, and skill extraction.",
    )
    parser.add_argument(
        "--api-url",
        default=os.getenv("AI_VILLAGE_API_URL", "http://127.0.0.1:8000"),
        help="Running Mission Control API URL (default: http://127.0.0.1:8000).",
    )
    parser.add_argument(
        "--direct",
        action="store_true",
        help="Operate directly on SQLite container instead of HTTP API.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser(
        "assess",
        parents=[common],
        help="Run full capability assessment across departments, tools, and skills.",
    )

    p_plan = sub.add_parser(
        "plan",
        parents=[common],
        help="Create a bounded campaign and generate a training wave without executing.",
    )
    p_plan.add_argument("--title", default="AI-Village Training Wave", help="Campaign title.")
    p_plan.add_argument("--goal", default="Practice priority non-mastered capabilities across departments.", help="Campaign goal.")
    p_plan.add_argument("--departments", default="", help="Comma-separated department IDs.")
    p_plan.add_argument("--max-tasks", type=int, default=6, help="Max tasks per wave.")
    p_plan.add_argument("--timeout", type=float, default=600.0, help="Per-step timeout seconds (default: 600.0).")
    p_plan.add_argument(
        "--track",
        choices=("standard", "academic_research", "tool_grounded"),
        default="standard",
        help="Training task track ('standard', 'academic_research', or 'tool_grounded').",
    )

    p_train = sub.add_parser(
        "train",
        parents=[common],
        help="Create (or run existing) bounded learning campaign.",
    )
    p_train.add_argument("--campaign-id", default="", help="Optional existing campaign ID to execute.")
    p_train.add_argument("--title", default="Initial Village Training Wave", help="Campaign title.")
    p_train.add_argument("--goal", default="Train core departments on real tasks and capture reusable skills.", help="Goal.")
    p_train.add_argument("--departments", default="reception,marketing,service,it,qa,process", help="Comma-separated departments.")
    p_train.add_argument("--max-tasks", type=int, default=6, help="Max tasks per wave (default: 6).")
    p_train.add_argument("--max-retries", type=int, default=1, help="Max retries per task.")
    p_train.add_argument("--max-failures", type=int, default=2, help="Auto-pause consecutive failures limit.")
    p_train.add_argument("--max-failure-rate", type=float, default=0.6, help="Wave failure rate threshold (0.0 < r <= 1.0).")
    p_train.add_argument("--timeout", type=float, default=600.0, help="Per-step timeout seconds (default: 600.0).")
    p_train.add_argument("--max-tokens", type=int, default=None, help="Optional token budget ceiling per wave.")
    p_train.add_argument(
        "--track",
        choices=("standard", "academic_research", "tool_grounded"),
        default="standard",
        help="Training task track ('standard', 'academic_research', or 'tool_grounded').",
    )
    p_train.add_argument("--no-wait", action="store_true", help="Return immediately after starting background execution.")
    p_train.add_argument("--sync", action="store_true", help="Run synchronously in a single HTTP call instead of polling.")
    p_train.add_argument("--poll-interval", type=float, default=5.0, help="Polling interval in seconds (default: 5.0).")

    p_stat = sub.add_parser(
        "status",
        parents=[common],
        help="Inspect current learning memory overview or one campaign.",
    )
    p_stat.add_argument("--campaign-id", default="", help="Optional campaign ID for task-level breakdown.")

    p_res = sub.add_parser(
        "resume",
        parents=[common],
        help="Resume a PAUSED, NEEDS_REVIEW, or WAITING_FOR_RESOURCES campaign from checkpoint.",
    )
    p_res.add_argument("campaign_id", help="Target campaign ID.")
    p_res.add_argument("--no-wait", action="store_true", help="Return immediately after resuming background execution.")
    p_res.add_argument("--sync", action="store_true", help="Resume synchronously in a single HTTP call instead of polling.")
    p_res.add_argument("--poll-interval", type=float, default=5.0, help="Polling interval in seconds (default: 5.0).")

    p_ext = sub.add_parser(
        "extract-skills",
        parents=[common],
        help="Analyze accumulated patterns and extract Skill Candidates.",
    )
    p_ext.add_argument("--min-occurrences", type=int, default=2, help="Minimum pattern recurrence.")
    p_ext.add_argument("--departments", default="", help="Optional single department filter.")

    p_ing = sub.add_parser(
        "ingest-doc",
        parents=[common],
        help="Ingest a curated academic reference into a department Knowledge Vault.",
    )
    p_ing.add_argument("--department", required=True, help="Target department ID.")
    p_ing.add_argument("--title", required=True, help="Knowledge entry title.")
    p_ing.add_argument(
        "--category",
        default="standard",
        choices=("architecture", "standard", "playbook", "research_finding", "postmortem", "deliverable_summary"),
        help="Knowledge category.",
    )
    p_ing.add_argument("--content", default="", help="Inline Markdown content.")
    p_ing.add_argument("--file", default="", help="Optional path to UTF-8 Markdown file.")
    p_ing.add_argument("--tags", default="academic", help="Comma-separated tags.")
    p_ing.add_argument("--source-url", default="", help="Verified authoritative source URL(s), comma-separated.")

    p_col = sub.add_parser(
        "collaborate",
        parents=[common],
        help="Run a cross-department 3-step DAG collaboration scenario.",
    )
    p_col.add_argument(
        "--scenario",
        default="research_pipeline",
        choices=("research_pipeline", "engineering_delivery", "governance_optimization"),
        help="Built-in cross-department collaboration scenario.",
    )
    p_col.add_argument("--auto-meeting", action="store_true", help="Enable autonomous Master-supervised meeting if supported.")
    p_col.add_argument("--no-wait", action="store_true", help="Return immediately after submitting collaboration DAG.")
    p_col.add_argument("--sync", action="store_true", help="Execute synchronously in one HTTP call.")
    p_col.add_argument("--poll-interval", type=float, default=5.0, help="Polling interval in seconds (default: 5.0).")
    p_col.add_argument("--timeout", type=float, default=600.0, help="Step/pipeline timeout in seconds (1..3600, default: 600.0).")

    return parser


def _parse_csv(raw: str) -> list[str]:
    return [part.strip() for part in (raw or "").split(",") if part.strip()]


def run_cli(argv: Sequence[str] | None = None) -> int:
    """Execute one learning CLI subcommand cleanly and print JSON summary."""
    parser = build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)
    if hasattr(args, "timeout") and not (1.0 <= float(args.timeout) <= 3600.0):
        raise ValueError("--timeout must be between 1.0 and 3600.0 seconds.")

    if not args.direct:
        if args.command == "assess":
            out = _api_request(api_url=args.api_url, method="POST", path="/api/v1/learning/assessments", payload={})
            print(json.dumps(out, indent=2, ensure_ascii=False))
            return 0
        if args.command == "plan":
            payload = {
                "title": args.title,
                "goal": args.goal,
                "target_departments": _parse_csv(args.departments),
                "max_tasks_per_wave": args.max_tasks,
                "step_timeout_seconds": args.timeout,
                "track": args.track,
                "auto_generate_wave": True,
            }
            out = _api_request(api_url=args.api_url, method="POST", path="/api/v1/learning/campaigns", payload=payload)
            print(json.dumps(out, indent=2, ensure_ascii=False))
            return 0
        if args.command == "train":
            cid = args.campaign_id.strip()
            if not cid:
                created = _api_request(
                    api_url=args.api_url,
                    method="POST",
                    path="/api/v1/learning/campaigns",
                    payload={
                        "title": args.title,
                        "goal": args.goal,
                        "target_departments": _parse_csv(args.departments),
                        "track": args.track,
                        "limits": {
                            "max_tasks_per_wave": args.max_tasks,
                            "max_retries_per_task": args.max_retries,
                            "max_consecutive_failures": args.max_failures,
                            "max_failure_rate": args.max_failure_rate,
                            "step_timeout_seconds": args.timeout,
                            "max_tokens_per_wave": args.max_tokens,
                        },
                        "auto_generate_wave": True,
                    },
                )
                assert isinstance(created, dict)
                cid = str(created["campaign"]["campaign_id"])
            if args.sync:
                res = _api_request(
                    api_url=args.api_url,
                    method="POST",
                    path=f"/api/v1/learning/campaigns/{cid}/start",
                    payload={"execute_mode": "sync", "max_tasks": args.max_tasks},
                    timeout=max(300.0, args.max_tasks * (args.timeout + 45.0)),
                )
            else:
                res = _api_request(
                    api_url=args.api_url,
                    method="POST",
                    path=f"/api/v1/learning/campaigns/{cid}/start",
                    payload={"execute_mode": "background", "max_tasks": args.max_tasks},
                    timeout=60.0,
                )
                if not args.no_wait:
                    snap = _wait_campaign_completion(
                        api_url=args.api_url,
                        campaign_id=cid,
                        poll_interval=args.poll_interval,
                    )
                    res = {"accepted": True, "execute_mode": "background", **snap}
            print(json.dumps(res, indent=2, ensure_ascii=False))
            return 0
        if args.command == "status":
            if args.campaign_id.strip():
                out = _api_request(
                    api_url=args.api_url,
                    method="GET",
                    path=f"/api/v1/learning/campaigns/{args.campaign_id.strip()}",
                )
            else:
                out = _api_request(api_url=args.api_url, method="GET", path="/api/v1/learning/overview")
            print(json.dumps(out, indent=2, ensure_ascii=False))
            return 0
        if args.command == "resume":
            if args.sync:
                out = _api_request(
                    api_url=args.api_url,
                    method="POST",
                    path=f"/api/v1/learning/campaigns/{args.campaign_id}/resume",
                    payload={"execute_mode": "sync"},
                    timeout=600.0,
                )
            else:
                out = _api_request(
                    api_url=args.api_url,
                    method="POST",
                    path=f"/api/v1/learning/campaigns/{args.campaign_id}/resume",
                    payload={"execute_mode": "background"},
                    timeout=60.0,
                )
                if not args.no_wait:
                    snap = _wait_campaign_completion(
                        api_url=args.api_url,
                        campaign_id=args.campaign_id,
                        poll_interval=args.poll_interval,
                    )
                    out = {"accepted": True, "execute_mode": "background", **snap}
            print(json.dumps(out, indent=2, ensure_ascii=False))
            return 0
        if args.command == "extract-skills":
            out = _api_request(
                api_url=args.api_url,
                method="POST",
                path="/api/v1/learning/skills/extract",
                payload={
                    "min_occurrences": args.min_occurrences,
                    "department": args.departments.strip() or None,
                },
            )
            print(json.dumps(out, indent=2, ensure_ascii=False))
            return 0
        if args.command == "ingest-doc":
            body_text = args.content.strip()
            if not body_text and args.file.strip():
                body_text = Path(args.file.strip()).read_text(encoding="utf-8").strip()
            if not body_text:
                raise ValueError("Provide either --content or --file with non-empty Markdown.")
            out = _api_request(
                api_url=args.api_url,
                method="POST",
                path="/api/v1/learning/knowledge",
                payload={
                    "department": args.department.strip(),
                    "title": args.title.strip(),
                    "category": args.category,
                    "content_markdown": body_text,
                    "tags": _parse_csv(args.tags),
                    "sources": _parse_csv(args.source_url),
                },
            )
            print(json.dumps(out, indent=2, ensure_ascii=False))
            return 0
        if args.command == "collaborate":
            mode = "sync" if args.sync else "background"
            out = _api_request(
                api_url=args.api_url,
                method="POST",
                path="/api/v1/learning/collaboration/run",
                payload={
                    "scenario": args.scenario,
                    "auto_meeting": bool(args.auto_meeting),
                    "execute_mode": mode,
                },
                timeout=600.0 if args.sync else 60.0,
            )
            assert isinstance(out, dict)
            if not args.sync and not args.no_wait and out.get("task_id"):
                task_snap = _wait_task_completion(
                    api_url=args.api_url,
                    task_id=str(out["task_id"]),
                    poll_interval=args.poll_interval,
                )
                out = {**out, "task": task_snap, "status": task_snap.get("status")}
            print(json.dumps(out, indent=2, ensure_ascii=False))
            return 0

    # --direct mode executes cleanly in-process against the shared SQLite container.
    auth = _default_cli_auth()
    c = build_application_container(
        _default_cli_config(),
        overrides=ApplicationOverrides(run_process_reconciler_on_startup=True),
        now=datetime.now(timezone.utc),
    )
    try:
        if args.command == "assess":
            rec = c.capability_registry.run_initial_assessment(auth_context=auth)
            print(json.dumps(rec.model_dump(mode="json"), indent=2, ensure_ascii=False))
            return 0
        if args.command == "plan":
            depts = _parse_csv(args.departments)
            camp = c.learning_campaigns.create_campaign(
                title=args.title,
                goal=args.goal,
                auth_context=auth,
                target_departments=depts,
                limits=CampaignLimits(max_tasks_per_wave=args.max_tasks, step_timeout_seconds=args.timeout),
            )
            gen = c.task_generator.generate_wave(
                campaign_id=camp.campaign_id,
                departments=depts,
                max_tasks=args.max_tasks,
                track=args.track,
            )
            added = c.learning_campaigns.enqueue_tasks(camp.campaign_id, gen, auth_context=auth)
            print(
                json.dumps(
                    {
                        "campaign": (c.learning_campaigns.get_campaign(camp.campaign_id) or camp).model_dump(mode="json"),
                        "generated_tasks": [t.model_dump(mode="json") for t in added],
                    },
                    indent=2,
                    ensure_ascii=False,
                )
            )
            return 0
        if args.command == "train":
            cid = args.campaign_id.strip()
            depts = _parse_csv(args.departments)
            if not cid:
                camp = c.learning_campaigns.create_campaign(
                    title=args.title,
                    goal=args.goal,
                    auth_context=auth,
                    target_departments=depts,
                    limits=CampaignLimits(
                        max_tasks_per_wave=args.max_tasks,
                        max_retries_per_task=args.max_retries,
                        max_consecutive_failures=args.max_failures,
                        max_failure_rate=args.max_failure_rate,
                        step_timeout_seconds=args.timeout,
                        max_tokens_per_wave=args.max_tokens,
                    ),
                )
                gen = c.task_generator.generate_wave(
                    campaign_id=camp.campaign_id,
                    departments=depts,
                    max_tasks=args.max_tasks,
                    track=args.track,
                )
                c.learning_campaigns.enqueue_tasks(camp.campaign_id, gen, auth_context=auth)
                cid = camp.campaign_id
            done = c.learning_campaigns.run_wave(
                cid,
                executor=lambda cm, ti, au: execute_campaign_task_via_coordinator(c, cm, ti, au),
                auth_context=auth,
                max_tasks=args.max_tasks,
            )
            print(
                json.dumps(
                    {
                        "campaign": done.model_dump(mode="json"),
                        "tasks": [t.model_dump(mode="json") for t in c.learning_campaigns.list_campaign_tasks(cid)],
                    },
                    indent=2,
                    ensure_ascii=False,
                )
            )
            return 0
        if args.command == "status":
            if args.campaign_id.strip():
                camp = c.learning_campaigns.get_campaign(args.campaign_id.strip())
                out = {
                    "campaign": camp.model_dump(mode="json") if camp else None,
                    "tasks": [t.model_dump(mode="json") for t in c.learning_campaigns.list_campaign_tasks(args.campaign_id.strip())],
                }
            else:
                out = {
                    **c.store.learning.get_learning_overview_counts(),
                    "latest_assessment": (a.model_dump(mode="json") if (a := c.store.learning.get_latest_assessment()) else None),
                }
            print(json.dumps(out, indent=2, ensure_ascii=False))
            return 0
        if args.command == "resume":
            done = c.learning_campaigns.resume_campaign(
                args.campaign_id,
                auth_context=auth,
                executor=lambda cm, ti, au: execute_campaign_task_via_coordinator(c, cm, ti, au),
            )
            print(json.dumps(done.model_dump(mode="json"), indent=2, ensure_ascii=False))
            return 0
        if args.command == "extract-skills":
            created = c.skill_factory.extract_candidates_from_patterns(
                auth_context=auth,
                min_occurrences=args.min_occurrences,
                department=args.departments.strip() or None,
            )
            print(json.dumps({"created_count": len(created), "candidates": [p.model_dump(mode="json") for p in created]}, indent=2, ensure_ascii=False))
            return 0
        if args.command == "ingest-doc":
            body_text = args.content.strip()
            if not body_text and args.file.strip():
                body_text = Path(args.file.strip()).read_text(encoding="utf-8").strip()
            if not body_text:
                raise ValueError("Provide either --content or --file with non-empty Markdown.")
            entry = c.evidence_vault.record_knowledge(
                auth_context=auth,
                title=args.title.strip()[:200],
                category=args.category,
                content_markdown=body_text,
                timestamp=datetime.now(timezone.utc),
                access_scope="global",
                department=args.department.strip(),
                tags=_parse_csv(args.tags),
                metadata={"sources": _parse_csv(args.source_url)} if _parse_csv(args.source_url) else {},
                approval_status="APPROVED",
            )
            print(json.dumps({"created": True, "entry": entry.model_dump(mode="json")}, indent=2, ensure_ascii=False))
            return 0
        if args.command == "collaborate":
            from core.learning.task_generator import get_collaboration_scenario
            from core.runtime.pipeline import PipelineExecutionRequest, PipelineStepInput

            step_timeout = min(float(args.timeout), 3600.0)
            tpl = get_collaboration_scenario(args.scenario)
            steps = [
                PipelineStepInput(
                    step_id=str(item["step_id"]),
                    title=str(item["title"]),
                    description=str(item["prompt"]),
                    depends_on=[str(d) for d in item.get("depends_on", [])],
                    allowed_read_paths=[str(p) for p in item.get("allowed_read_paths", [])],
                    expected_outputs=[str(o) for o in item["expected_outputs"]],
                    allowed_write_paths=[str(o) for o in item["expected_outputs"]],
                    acceptance_criteria=[str(cr) for cr in item["acceptance_criteria"]],
                    proposed_agent_ids=[str(item["agent_id"])],
                    timeout_seconds=step_timeout,
                )
                for item in tpl["steps"]
            ]
            res = c.coordinator.execute_pipeline(
                PipelineExecutionRequest(
                    prompt=tpl["title"],
                    title=tpl["title"],
                    steps=steps,
                    auto_plan=False,
                    orchestration_mode="team",
                    auto_meeting=bool(args.auto_meeting),
                    safe_retry=False,
                    max_retries=0,
                    timeout_seconds=step_timeout,
                    auth_context=auth,
                )
            )
            print(json.dumps({"task_id": res.task_id, "status": res.task_status, "qa_status": res.qa_status}, indent=2, ensure_ascii=False))
            return 0
    finally:
        shutdown_application(c)
    return 1


if __name__ == "__main__":
    raise SystemExit(run_cli(sys.argv[1:]))
