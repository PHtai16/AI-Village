"""Batch 3 verification tests: 9-Department Task Generator, Skill Factory Loop & Runtime Skill Reuse."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pytest

from api.bootstrap import ApplicationOverrides, build_application_container, shutdown_application
from core.governance.models import TrustedAuthContext
from core.learning.models import LearningExperienceRecord
from core.runtime.container_contracts import ApplicationConfig
from core.runtime.pipeline import PipelineExecutionRequest
from core.skills.models import ActivateSkillRequest, RollbackSkillRequest
from engines.antigravity.skill_bridge import AntigravitySkillBridge
from engines.connections import EngineConnectionRef
from engines.contract import (
    EngineAdapter,
    EngineCapabilities,
    EnginePlatformKind,
    EngineRequest,
    EngineResult,
    EngineTelemetry,
)
from engines.registry import EngineRegistry

REPO_ROOT = Path(__file__).resolve().parents[2]


def _utc(hour: int = 11, minute: int = 0) -> datetime:
    return datetime(2026, 12, 5, hour, minute, 0, tzinfo=timezone.utc)


def _op_auth() -> TrustedAuthContext:
    return TrustedAuthContext(
        actor_id="operator.alice",
        actor_kind="human_operator",
        auth_source="operator_session",
        authenticated=True,
        allowed_actions=["*"],
        allowed_tools=["*"],
    )


def _cfg(tmp_path: Path) -> ApplicationConfig:
    return ApplicationConfig(
        db_path=tmp_path / "batch3.db",
        workspace_root=tmp_path / "ws",
        output_root=tmp_path / "out",
        managed_temp_root=tmp_path / "tmp",
        runtime_dir=tmp_path / "rt",
        agents_dir=REPO_ROOT / "agents",
    )


class _SkillAwareStubAdapter(EngineAdapter):
    """Fake EngineAdapter forwarding AntigravitySkillBridge projection cleanly."""

    def __init__(self, skill_bridge: AntigravitySkillBridge) -> None:
        self._bridge = skill_bridge
        self.seen_requests: list[dict[str, Any]] = []

    @property
    def provider_id(self) -> str:
        return "antigravity"

    @property
    def adapter_id(self) -> str:
        return "antigravity_cli"

    @property
    def platform_kind(self) -> EnginePlatformKind:
        return "agent_execution_platform"

    def get_capabilities(self, connection: EngineConnectionRef | None = None) -> EngineCapabilities:
        return EngineCapabilities(
            provider_id="antigravity",
            adapter_id="antigravity_cli",
            platform_kind="agent_execution_platform",
            text_generation="SUPPORTED",
            structured_output="SUPPORTED",
            streaming="SUPPORTED",
            native_tool_execution="SUPPORTED",
            workspace_access="SUPPORTED",
            session_continuation="SUPPORTED",
            cancellation="SUPPORTED",
            usage_telemetry="SUPPORTED",
            requires_authentication=False,
        )

    def execute_cancellable(
        self,
        request: EngineRequest,
        *,
        connection: EngineConnectionRef | None = None,
        on_event: object = None,
        cancel_event: object = None,
        on_cancel_controller: object = None,
    ) -> EngineResult:
        return self.execute(request, connection=connection)

    def execute(
        self,
        request: EngineRequest,
        *,
        connection: EngineConnectionRef | None = None,
        on_event: object = None,
    ) -> EngineResult:
        now = datetime.now(timezone.utc)
        ws_root = Path(request.workspace_path)
        task_id = str(request.metadata.get("task_id") or "")
        agent_id = str(request.metadata.get("agent_id") or "service.delivery_coordinator")
        dept = str(request.metadata.get("department") or "service")
        raw_req_sk = request.metadata.get("requested_skills")
        if isinstance(raw_req_sk, str):
            req_skills = [s.strip() for s in raw_req_sk.split(",") if s.strip()]
        else:
            req_skills = [str(s).strip() for s in (raw_req_sk or ()) if str(s).strip()]
        ws_root.mkdir(parents=True, exist_ok=True)
        prep = self._bridge.prepare_slot_workspace(
            ws_root,
            agent_id=agent_id,
            department=dept,
            extra_skills=req_skills,
        )
        self.seen_requests.append(
            {
                "agent_id": agent_id,
                "requested_skills": req_skills,
                "projected_skills": list(prep.projected_skills),
                "skills_on_disk": [p.name for p in (ws_root / ".agents" / "skills").iterdir()]
                if (ws_root / ".agents" / "skills").is_dir()
                else [],
            }
        )
        out_dir = ws_root / "workspace" / task_id / "outputs" if task_id else ws_root
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "result.md").write_text("# Result\n\nExecuted with skill reuse.\n", encoding="utf-8")
        return EngineResult(
            request_id=request.request_id,
            provider_id="antigravity",
            adapter_id="antigravity_cli",
            connection_id="default_antigravity",
            platform_kind="agent_execution_platform",
            status="SUCCEEDED",
            response_text="# Result\n\nExecuted with skill reuse.\n",
            started_at=now,
            finished_at=now,
            duration_ms=5,
            telemetry=EngineTelemetry(
                duration_ms=5,
                telemetry_status="UNAVAILABLE_FROM_PROVIDER",
                telemetry_source="unavailable",
            ),
            metadata={"projected_skills": list(prep.projected_skills)},
        )


def test_task_generator_covers_all_9_departments_and_deduplicates(tmp_path: Path) -> None:
    """Generator interleaves all 9 departments, deduplicates tasks, and skips MASTERED capabilities."""
    c = build_application_container(_cfg(tmp_path), now=_utc(10, 0))
    auth = _op_auth()
    try:
        c.capability_registry.run_initial_assessment(auth_context=auth, timestamp=_utc(10, 1))
        camp = c.learning_campaigns.create_campaign(
            title="All 9 Dept Curriculum",
            goal="Verify multi-department coverage",
            auth_context=auth,
            timestamp=_utc(10, 2),
        )
        all_9 = ["reception", "marketing", "service", "it", "qa", "process", "resources", "hr", "vault"]
        tasks = c.task_generator.generate_wave(
            campaign_id=camp.campaign_id,
            departments=all_9,
            max_tasks=9,
            wave_number=1,
            timestamp=_utc(10, 3),
        )
        assert len(tasks) == 9
        assert {t.department for t in tasks} == set(all_9)

        # Deduplication prevents inserting duplicate fingerprints
        inserted_1 = c.learning_campaigns.enqueue_tasks(camp.campaign_id, tasks, auth_context=auth, timestamp=_utc(10, 3))
        inserted_2 = c.learning_campaigns.enqueue_tasks(camp.campaign_id, tasks, auth_context=auth, timestamp=_utc(10, 4))
        assert len(inserted_1) == 9
        assert len(inserted_2) == 0

        # Mastered capability is skipped automatically
        target_cap = tasks[0].capability_id
        c.capability_registry.record_practice_outcome(
            capability_id=target_cap, succeeded=True, verified=True, score=0.95, transfer_score=0.92, timestamp=_utc(10, 5)
        )
        c.capability_registry.record_practice_outcome(
            capability_id=target_cap, succeeded=True, verified=True, score=0.95, transfer_score=0.92, timestamp=_utc(10, 6)
        )
        next_batch = c.task_generator.generate_wave(
            campaign_id=camp.campaign_id,
            max_tasks=20,
            wave_number=2,
            timestamp=_utc(10, 7),
        )
        assert all(t.capability_id != target_cap for t in next_batch)
    finally:
        shutdown_application(c)


def test_skill_extraction_approval_gate_runtime_reuse_and_regression(tmp_path: Path) -> None:
    """Verify full loop: Experience -> Candidate -> IT/QA -> Human Approval -> Runtime Reuse by another agent -> Regression check."""
    cfg = _cfg(tmp_path)
    # Build container once cleanly using a SkillBridge wired to runtime skills_root
    rt_skills_root = cfg.runtime_dir / "skills"
    rt_skills_root.mkdir(parents=True, exist_ok=True)
    holder: dict[str, Any] = {"svc": None}

    def _lister() -> list[dict[str, str]]:
        svc = holder["svc"]
        if not svc:
            return []
        items: list[dict[str, str]] = []
        for d in svc.list_approved_skills():
            pkg = svc.get_package(d.skill_id, d.version)
            items.append(
                {
                    "id": d.skill_id,
                    "name": pkg.frontmatter.name if pkg is not None else d.skill_id,
                    "description": d.summary,
                }
            )
        return items

    def _locator(name: str) -> Path | None:
        svc = holder["svc"]
        if svc is None:
            return None
        ptr = svc.get_active_pointer(name)
        if ptr is None or ptr.active_version is None:
            return None
        pkg = svc.get_package(name, ptr.active_version)
        if pkg is None or pkg.lifecycle_status != "APPROVED":
            return None
        d = rt_skills_root / "approved" / pkg.skill_id / pkg.version
        return d if (d / "SKILL.md").is_file() else None

    test_bridge = AntigravitySkillBridge(
        host_skill_roots=[],
        approved_skill_lister=_lister,
        approved_skill_locator=_locator,
    )
    stub_adapter = _SkillAwareStubAdapter(test_bridge)
    reg = EngineRegistry()
    reg.register_adapter(stub_adapter, set_default_for_provider=True)

    c = build_application_container(
        cfg,
        overrides=ApplicationOverrides(engine_registry=reg),
        now=_utc(11, 0),
    )
    holder["svc"] = c.skill_service
    auth = _op_auth()

    try:
        c.capability_registry.ensure_seeded(timestamp=_utc(11, 0))
        # Seed repeated experiences for a capability so SkillFactory builds a validated Candidate
        for idx in range(2):
            c.store.learning.upsert_experience(
                LearningExperienceRecord(
                    idempotency_key=f"seed:exp:{idx}",
                    task_id=f"tsk_seed_{idx}",
                    department="service",
                    agent_ids=["service.delivery_coordinator"],
                    classification="SUCCESSFUL",
                    task_status="COMPLETED",
                    qa_status="VERIFIED_PASS",
                    capability_tags=["service_docx_report_delivery"],
                    summary="Delivered formatted DOCX report cleanly.",
                    lessons=["Always include executive summary and clean table headers."],
                    created_at=_utc(11, 1),
                )
            )

        candidates = c.skill_factory.extract_candidates_from_patterns(
            auth_context=auth,
            min_occurrences=2,
            department="service",
            timestamp=_utc(11, 2),
        )
        assert len(candidates) >= 1
        cand = candidates[0]
        assert cand.lifecycle_status == "CANDIDATE"
        assert cand.approved_for_production is False

        # Candidate must NOT be discoverable or projected before approval!
        assert c.skill_factory.discover_approved_skills_for_task(prompt=cand.frontmatter.name, department="service") == []

        it_rev, bm_rec, prop = c.skill_factory.run_technical_and_qa_pipeline(
            skill_id=cand.skill_id,
            version=cand.version,
            auth_context=auth,
            transfer_score=0.9,
            timestamp=_utc(11, 3),
        )
        assert it_rev.passed is True
        assert bm_rec.benchmark_status == "PASSED"
        assert prop.proposal_status == "PENDING_APPROVAL"
        assert prop.approval_id is not None

        # Unauthorized worker activation MUST fail closed
        worker_actor = TrustedAuthContext(
            actor_id="it.artifact_worker",
            actor_kind="worker_agent",
            auth_source="application_boundary",
            authenticated=True,
            allowed_actions=["task.read"],
            allowed_tools=[],
        )
        with pytest.raises(Exception):
            c.skill_service.activate_skill_version(
                ActivateSkillRequest(proposal_id=prop.proposal_id, approval_id=prop.approval_id, timestamp=_utc(11, 4)),
                auth_context=worker_actor,
            )

        # Operator approves pending request via ApprovalService and activates skill
        c.approval_service.decide_approval(
            prop.approval_id,
            decider=auth,
            approved=True,
            reason="Verified benchmark PASS and safe markdown procedure.",
            timestamp=_utc(11, 5),
        )
        outcome = c.skill_service.activate_skill_version(
            ActivateSkillRequest(proposal_id=prop.proposal_id, approval_id=prop.approval_id, timestamp=_utc(11, 6)),
            auth_context=auth,
        )
        assert outcome.package.lifecycle_status == "APPROVED"

        # A DIFFERENT task/agent executes a similar request -> auto-discovers, projects SKILL.md, and emits skill.usage_observed
        res = c.coordinator.execute_pipeline(
            PipelineExecutionRequest(
                prompt=f"Create a Vietnamese DOCX report delivery using {cand.frontmatter.name}",
                title="Cross-agent reuse verification",
                auth_context=auth,
                auto_plan=False,
                orchestration_mode="fast",
                timeout_seconds=120.0,
            )
        )
        assert res.task_status == "COMPLETED"
        assert len(stub_adapter.seen_requests) >= 1
        last_seen = stub_adapter.seen_requests[-1]
        assert cand.skill_id in last_seen["requested_skills"]
        assert cand.skill_id in last_seen["projected_skills"]
        assert cand.skill_id in last_seen["skills_on_disk"]

        # Retrospective proves skill was actually OBSERVED in execution!
        assert res.retrospective_id is not None
        retro = c.store.process.get_by_retrospective_id(res.retrospective_id)
        assert retro is not None
        assert retro.summary.skill_usage_status == "OBSERVED"
        assert cand.skill_id in retro.summary.skills_invoked

        # Health monitor detects simulated post-activation regression cleanly
        for i in range(3):
            c.store.learning.upsert_experience(
                LearningExperienceRecord(
                    idempotency_key=f"reg:{i}",
                    task_id=f"tsk_reg_{i}",
                    department="service",
                    classification="FAILED",
                    task_status="FAILED",
                    qa_status="VERIFIED_FAIL",
                    skills_invoked=[cand.skill_id],
                    summary="Simulated degradation after change",
                    created_at=_utc(11, 10),
                )
            )
        health = c.skill_factory.evaluate_skill_health_and_regressions(
            skill_id=cand.skill_id, auth_context=auth, timestamp=_utc(11, 11)
        )
        assert health["degraded"] is True
        assert health["recommended_action"] == "DISABLE"
    finally:
        shutdown_application(c)
