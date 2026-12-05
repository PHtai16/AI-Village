"""Batch 4 & 5 E2E Verification: 17-step Continuous Learning lifecycle, Cross-Model Injection, API & CLI."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient
import pytest

from api.app import create_api_app
from api.auth import LocalPolicyAuthResolver
from api.bootstrap import ApplicationOverrides, build_application_container, shutdown_application
from api.learning_cli import run_cli
from core.governance.models import TrustedAuthContext
from core.learning.campaigns import CampaignTaskExecutionOutcome
from core.learning.models import LearningExperienceRecord
from core.runtime.container_contracts import ApplicationConfig
from engines.antigravity.skill_bridge import AntigravitySkillBridge
from engines.connections import CredentialResolver, EngineConnectionRef
from engines.contract import (
    EngineAdapter,
    EngineCapabilities,
    EnginePlatformKind,
    EngineRequest,
    EngineResult,
    EngineTelemetry,
)
from engines.providers.gemini import GoogleGeminiAdapter
from engines.registry import EngineRegistry

REPO_ROOT = Path(__file__).resolve().parents[2]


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
        db_path=tmp_path / "e2e_learning.db",
        workspace_root=tmp_path / "ws",
        output_root=tmp_path / "out",
        managed_temp_root=tmp_path / "tmp",
        runtime_dir=tmp_path / "rt",
        agents_dir=REPO_ROOT / "agents",
    )


class _DeterministicLearningAdapter(EngineAdapter):
    """EngineAdapter stub bridging live AntigravitySkillBridge and generating task deliverables."""

    def __init__(self, bridge: AntigravitySkillBridge) -> None:
        self._bridge = bridge
        self.calls: list[dict[str, Any]] = []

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
        ws_dir = Path(request.workspace_path)
        task_id = str(request.metadata.get("task_id") or "")
        agent_id = str(request.metadata.get("agent_id") or "service.delivery_coordinator")
        dept = str(request.metadata.get("department") or "service")
        raw_req_sk = request.metadata.get("requested_skills")
        req_sk = (
            [s.strip() for s in raw_req_sk.split(",") if s.strip()]
            if isinstance(raw_req_sk, str)
            else list(raw_req_sk or [])
        )
        ws_dir.mkdir(parents=True, exist_ok=True)
        prep = self._bridge.prepare_slot_workspace(
            ws_dir,
            agent_id=agent_id,
            department=dept,
            extra_skills=req_sk,
        )
        self.calls.append(
            {
                "task_id": task_id,
                "agent_id": agent_id,
                "department": dept,
                "prompt": request.prompt,
                "context": request.context or "",
                "requested_skills": req_sk,
                "projected_skills": list(prep.projected_skills),
            }
        )
        out_dir = ws_dir / "workspace" / task_id / "outputs" if task_id else ws_dir
        out_dir.mkdir(parents=True, exist_ok=True)
        # Write expected output markdown cleanly so every generated campaign task delivers real content.
        for fname in (
            "triage_plan.md",
            "research_brief.md",
            "service_report.md",
            "solution.md",
            "qa_audit.md",
            "skill_blueprint.md",
            "result.md",
            "01_intake_brief.md",
            "02_prisma_research.md",
            "03_vault_knowledge_card.md",
            "academic_intake_framework.md",
            "academic_research_synthesis.md",
            "academic_service_deliverable.md",
            "academic_it_architecture.md",
            "academic_qa_matrix.md",
            "academic_process_playbook.md",
            "academic_finops_policy.md",
            "academic_competency_model.md",
            "academic_vault_standard.md",
        ):
            (out_dir / fname).write_text(f"# Deliverable ({dept})\n\nCompleted for {task_id}.\n", encoding="utf-8")

        return EngineResult(
            request_id=request.request_id,
            provider_id="antigravity",
            adapter_id="antigravity_cli",
            connection_id="default_antigravity",
            platform_kind="agent_execution_platform",
            status="SUCCEEDED",
            response_text=f"Completed {dept} deliverable for {task_id}.",
            started_at=now,
            finished_at=now,
            duration_ms=10,
            telemetry=EngineTelemetry(
                input_tokens=100,
                output_tokens=50,
                total_tokens=150,
                duration_ms=10,
                telemetry_status="VERIFIED_MEASURED",
                telemetry_source="provider_cli",
            ),
            metadata={"projected_skills": list(prep.projected_skills)},
        )


def test_full_17_step_learning_e2e_via_http_api(tmp_path: Path) -> None:
    """Prove all 17 steps of Part 12.3 end-to-end through FastAPI + real SQLite + Approval Gate."""
    cfg = _cfg(tmp_path)
    rt_skills_root = cfg.runtime_dir / "skills"
    rt_skills_root.mkdir(parents=True, exist_ok=True)
    holder: dict[str, Any] = {"svc": None}

    def _lister() -> list[dict[str, str]]:
        svc = holder["svc"]
        if not svc:
            return []
        return [
            {"id": d.skill_id, "name": (p.frontmatter.name if (p := svc.get_package(d.skill_id, d.version)) else d.skill_id), "description": d.summary}
            for d in svc.list_approved_skills()
        ]

    def _locator(name: str) -> Path | None:
        svc = holder["svc"]
        if svc is None:
            return None
        ptr = svc.get_active_pointer(name)
        if not ptr or not ptr.active_version:
            return None
        pkg = svc.get_package(name, ptr.active_version)
        if not pkg or pkg.lifecycle_status != "APPROVED":
            return None
        p = rt_skills_root / "approved" / pkg.skill_id / pkg.version
        return p if (p / "SKILL.md").is_file() else None

    bridge = AntigravitySkillBridge(
        host_skill_roots=[],
        approved_skill_lister=_lister,
        approved_skill_locator=_locator,
    )
    adapter = _DeterministicLearningAdapter(bridge)
    reg = EngineRegistry()
    reg.register_adapter(adapter, set_default_for_provider=True)

    c = build_application_container(
        cfg,
        overrides=ApplicationOverrides(engine_registry=reg, run_process_reconciler_on_startup=True),
        now=datetime(2026, 12, 5, 12, 0, tzinfo=timezone.utc),
    )
    holder["svc"] = c.skill_service
    app = create_api_app(
        c,
        auth_resolver=LocalPolicyAuthResolver(api_token=None, actor_id="operator.alice"),
        owns_container=False,
    )
    client = TestClient(app)

    try:
        # 1-3: Assess + create + run 2-task research/service campaign synchronously
        asm_resp = client.post("/api/v1/learning/assessments", json={})
        assert asm_resp.status_code == 201, asm_resp.text
        assert client.get("/api/v1/learning/assessments/latest").status_code == 200

        cmp_resp = client.post(
            "/api/v1/learning/campaigns",
            json={
                "title": "E2E 17-Step Service Learning",
                "goal": "Research and practice service reporting then reuse skill across agents.",
                "target_departments": ["service"],
                "max_tasks_per_wave": 2,
                "auto_generate_wave": True,
            },
        )
        assert cmp_resp.status_code == 201, cmp_resp.text
        cmp_id = cmp_resp.json()["campaign"]["campaign_id"]

        # 4-6: Run wave -> agents execute, runtime saves Experience rows cleanly
        run_resp = client.post(
            f"/api/v1/learning/campaigns/{cmp_id}/start",
            json={"execute_mode": "sync", "max_tasks": 2},
        )
        assert run_resp.status_code == 200, run_resp.text
        done_camp = run_resp.json()["campaign"]
        assert done_camp["status"] == "COMPLETED", json.dumps(run_resp.json(), indent=2)
        assert done_camp["progress"]["completed"] == 2

        exps_resp = client.get("/api/v1/learning/experiences?department=service")
        assert exps_resp.status_code == 200
        exps = exps_resp.json()
        assert len(exps) >= 2

        # Seed one more matching tag so extraction deterministically creates candidate if wave picked distinct caps
        target_cap = exps[0]["capability_tags"][0]
        c.store.learning.upsert_experience(
            LearningExperienceRecord(
                idempotency_key="e2e:extra:seed",
                task_id="tsk_e2e_seed",
                department="service",
                classification="SUCCESSFUL",
                task_status="COMPLETED",
                qa_status="VERIFIED_PASS",
                capability_tags=[target_cap],
                summary="Seed repeated capability execution for Skill extraction.",
                lessons=["Follow standard schema and validate output."],
                created_at=datetime(2026, 12, 5, 12, 2, tzinfo=timezone.utc),
            )
        )

        # 7-8: Extract Skill Candidate via HTTP API
        ext_resp = client.post(
            "/api/v1/learning/skills/extract",
            json={"min_occurrences": 2, "department": "service", "max_candidates": 2},
        )
        assert ext_resp.status_code == 201, ext_resp.text
        cands = ext_resp.json()["candidates"]
        assert len(cands) >= 1
        cand = cands[0]
        skill_id, version = cand["skill_id"], cand["version"]

        # 9-11: Run IT review + QA benchmark + Master proposal via HTTP API
        bm_resp = client.post(
            f"/api/v1/skills/{skill_id}/{version}/review-and-benchmark",
            json={"transfer_score": 0.92},
        )
        assert bm_resp.status_code == 200, bm_resp.text
        prop = bm_resp.json()["activation_proposal"]
        assert bm_resp.json()["it_review"]["passed"] is True
        assert bm_resp.json()["benchmark"]["benchmark_status"] == "PASSED"
        assert prop["proposal_status"] == "PENDING_APPROVAL"
        approval_id = prop["approval_id"]

        # 12: Human operator approves in Approval Center API -> settles & activates in one step
        dec_resp = client.post(
            f"/api/v1/approvals/{approval_id}/decide",
            json={"decision": "APPROVED", "reason": "Verified A/B pass and safe contract."},
        )
        assert dec_resp.status_code == 200, dec_resp.text
        dec_data = dec_resp.json()
        assert dec_data["status"] == "CONSUMED"
        assert dec_data["skill_activation"]["lifecycle_status"] == "APPROVED"
        assert dec_data["skill_activation"]["active_version"] == version

        # Duplicate /activate after one-step settlement must fail closed (one-time approval consumption)
        dup_act_resp = client.post(
            f"/api/v1/skills/{skill_id}/{version}/activate",
            json={"proposal_id": prop["proposal_id"], "approval_id": approval_id},
        )
        assert dup_act_resp.status_code == 409, dup_act_resp.text

        # 13-16: Trigger a DIFFERENT task/agent on similar non-identical prompt -> discovers, projects & uses skill
        cap_rec = c.capability_registry.get_capability(target_cap)
        assert cap_rec is not None
        transfer_task = c.task_generator.build_transfer_task(
            campaign_id=cmp_id,
            capability=cap_rec,
            skill_id=skill_id,
            sequence_index=99,
            wave_number=2,
        )
        sub_resp = client.post(
            "/api/v1/tasks",
            json={
                "title": transfer_task.title,
                "prompt": f"{transfer_task.prompt} ({cand['frontmatter']['name']})",
                "execute_mode": "sync",
                "orchestration_mode": "auto",
                "skills": [skill_id],
            },
        )
        assert sub_resp.status_code == 201, sub_resp.text
        assert any(skill_id in call["projected_skills"] for call in adapter.calls)

        # 17: Verify Overview, Knowledge, Compatibility & Skill Health endpoints show real accumulated truth
        ov_resp = client.get("/api/v1/learning/overview")
        assert ov_resp.status_code == 200
        ov = ov_resp.json()
        assert ov["experience_count"] >= 3
        assert ov["approved_skill_count"] >= 1
        assert ov["knowledge_entry_count"] >= 1
        assert ov["total_measured_tokens"] >= 150
        assert ov["total_actual_cost_usd"] is None

        health_resp = client.get(f"/api/v1/skills/{skill_id}/health")
        assert health_resp.status_code == 200
        assert health_resp.json()["invocations_observed"] >= 1

        compat_resp = client.get(f"/api/v1/learning/compatibility?skill_id={skill_id}")
        assert compat_resp.status_code == 200
        assert len(compat_resp.json()) >= 1
    finally:
        shutdown_application(c)


def test_cross_model_gemini_skill_injection_and_budget_api(tmp_path: Path) -> None:
    """Verify GoogleGeminiAdapter injects approved SKILL.md cleanly and budget API registers policies."""
    captured_posts: list[dict[str, Any]] = []

    class _FakeResp:
        status_code = 200

        def json(self) -> dict[str, Any]:
            return {
                "modelVersion": "gemini-2.5-flash",
                "candidates": [{"content": {"parts": [{"text": "Gemini OK"}]}, "finishReason": "STOP"}],
                "usageMetadata": {"promptTokenCount": 20, "candidatesTokenCount": 10, "totalTokenCount": 30},
            }

    def _fake_post(url: str, *, headers: dict[str, str], json: dict[str, Any], timeout: float) -> _FakeResp:
        captured_posts.append({"url": url, "body": json})
        return _FakeResp()

    class _MemCred(CredentialResolver):
        def resolve_secret(self, credential_ref: str) -> str | None:
            return "test-dummy-token-value" if credential_ref == "env:TEST_GEMINI" else None

        def is_configured(self, credential_ref: str) -> bool:
            return credential_ref == "env:TEST_GEMINI"

    gemini = GoogleGeminiAdapter(
        credential_resolver=_MemCred(),
        http_post=_fake_post,  # type: ignore[arg-type]
        default_model_id="gemini-2.5-flash",
        default_credential_ref="env:TEST_GEMINI",
        skill_markdown_resolver=lambda sid: (
            "# Standardized Playbook\nVerify inputs and write clean output."
            if sid == "skill_shared_ops"
            else None
        ),
    )
    req = EngineRequest(
        provider_id="google_gemini",
        model_id="gemini-2.5-flash",
        prompt="Summarize report",
        context="Base system context",
        workspace_path=str(tmp_path),
        metadata={"requested_skills": "skill_shared_ops"},
    )
    res = gemini.execute(req)
    assert res.status == "SUCCEEDED"
    assert res.metadata.get("injected_skills") == ["skill_shared_ops"]
    sys_text = captured_posts[0]["body"]["systemInstruction"]["parts"][0]["text"]
    assert "Verified AI-Village Skills" in sys_text
    assert "skill_shared_ops" in sys_text

    # Budget registration endpoint works cleanly
    c = build_application_container(_cfg(tmp_path), now=datetime(2026, 12, 5, 12, 30, tzinfo=timezone.utc))
    app = create_api_app(
        c,
        auth_resolver=LocalPolicyAuthResolver(api_token=None, actor_id="operator.alice"),
        owns_container=False,
    )
    client = TestClient(app)
    try:
        b_resp = client.post(
            "/api/v1/resources/budgets",
            json={
                "scope_kind": "PROVIDER_MODEL",
                "scope_ref": "antigravity",
                "provider_id": "antigravity",
                "total_tokens_limit": 200000,
                "warning_ratio": 0.8,
                "critical_ratio": 1.0,
                "policy_note": "Learning wave token budget limit",
            },
        )
        assert b_resp.status_code == 201, b_resp.text
        lst = client.get("/api/v1/resources/budgets")
        assert lst.status_code == 200
        assert len(lst.json()) >= 1
    finally:
        shutdown_application(c)


def test_learning_cli_direct_assess_plan_and_status(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    """Verify api.learning_cli runs assess, plan, and status cleanly in --direct mode."""
    monkeypatch.setenv("AI_VILLAGE_RUNTIME_DIR", str(tmp_path / "rt"))
    monkeypatch.setenv("AI_VILLAGE_DB_PATH", str(tmp_path / "cli.db"))
    monkeypatch.setenv("AI_VILLAGE_WORKSPACE_ROOT", str(tmp_path / "ws"))
    monkeypatch.setenv("AI_VILLAGE_OUTPUT_ROOT", str(tmp_path / "out"))

    assert run_cli(["--direct", "assess"]) == 0
    out_assess = json.loads(capsys.readouterr().out)
    assert out_assess["snapshot"]["capabilities_total"] >= 20

    assert run_cli(["--direct", "plan", "--departments", "it,qa", "--max-tasks", "2"]) == 0
    out_plan = json.loads(capsys.readouterr().out)
    assert len(out_plan["generated_tasks"]) == 2

    assert run_cli(["--direct", "status"]) == 0
    out_status = json.loads(capsys.readouterr().out)
    assert out_status["campaign_count"] == 1


def test_experience_capture_handles_vault_signature_and_legacy_fallback(tmp_path: Path) -> None:
    """Verify ExperienceCaptureService calls Vault list_artifacts/list_evidence with auth/timestamp and falls back on TypeError."""
    from datetime import datetime, timezone
    from types import SimpleNamespace
    from core.governance.models import TrustedAuthContext
    from core.learning.capabilities import CapabilityRegistryService
    from core.learning.experience import ExperienceCaptureService

    now = datetime(2026, 12, 5, 13, 0, tzinfo=timezone.utc)
    auth = TrustedAuthContext(
        actor_id="operator.test",
        actor_kind="human_operator",
        auth_source="test_fixture",
        authenticated=True,
        allowed_actions=["*"],
        allowed_tools=["*"],
    )
    c = build_application_container(_cfg(tmp_path), now=now)
    try:
        caps = CapabilityRegistryService(repo=c.store.learning)

        class _VaultRepo:
            def list_artifacts(self, *, auth_context: TrustedAuthContext, timestamp: datetime, task_id: str | None = None) -> list[Any]:
                assert auth_context.actor_id == "operator.test"
                assert timestamp == now
                assert task_id == "task_vault_1"
                return [SimpleNamespace(artifact_id="art_vault_99")]

            def list_evidence(self, *, auth_context: TrustedAuthContext, timestamp: datetime, task_id: str | None = None) -> list[Any]:
                return [SimpleNamespace(evidence_id="evd_vault_88")]

        svc = ExperienceCaptureService(
            repo=c.store.learning,
            capability_registry=caps,
            artifact_repo=_VaultRepo(),
            evidence_repo=_VaultRepo(),
        )
        rec = svc.capture_from_task_outcome(
            task_id="task_vault_1",
            run_id="run_vault_1",
            task_title="Vault artifact capture",
            task_description="Test",
            task_status="COMPLETED",
            department="reception",
            qa_status="VERIFIED_PASS",
            auth_context=auth,
            timestamp=now,
        )
        assert rec.artifact_ids == ["art_vault_99"]
        assert rec.evidence_ids == ["evd_vault_88"]
        assert rec.classification == "SUCCESSFUL"

        class _LegacyRepo:
            def list_artifacts(self, task_id: str | None = None) -> list[Any]:
                return [SimpleNamespace(artifact_id="art_legacy_1")]

            def list_evidence(self, task_id: str | None = None) -> list[Any]:
                return [SimpleNamespace(evidence_id="evd_legacy_2")]

        svc_legacy = ExperienceCaptureService(
            repo=c.store.learning,
            capability_registry=caps,
            artifact_repo=_LegacyRepo(),
            evidence_repo=_LegacyRepo(),
        )
        rec_legacy = svc_legacy.capture_from_task_outcome(
            task_id="task_legacy_1",
            run_id="run_legacy_1",
            task_title="Legacy fallback capture",
            task_description="Test",
            task_status="COMPLETED",
            department="it",
            qa_status="VERIFIED_PASS",
            auth_context=auth,
            timestamp=now,
        )
        assert rec_legacy.artifact_ids == ["art_legacy_1"]
        assert rec_legacy.evidence_ids == ["evd_legacy_2"]
    finally:
        shutdown_application(c)


def test_execute_campaign_task_disables_coordinator_double_retries() -> None:
    """Verify execute_campaign_task_via_coordinator sets safe_retry=False and max_retries=0."""
    from types import SimpleNamespace
    from api.routes_learning import execute_campaign_task_via_coordinator
    from core.governance.models import TrustedAuthContext
    from core.learning.models import CampaignLimits, LearningCampaignRecord, LearningCampaignTaskRecord

    seen_requests: list[Any] = []

    class _FakeCoordinator:
        def execute_pipeline(self, req: Any) -> Any:
            seen_requests.append(req)
            return SimpleNamespace(
                task_id="task_fake_1",
                run_id="run_fake_1",
                task_status="COMPLETED",
                qa_status="VERIFIED_PASS",
                retrospective_id=None,
                error_code=None,
                error_message=None,
                artifact_ids=[],
                total_tokens=10,
            )

    fake_container = SimpleNamespace(
        coordinator=_FakeCoordinator(),
        agent_registry=SimpleNamespace(get_agent=lambda _aid: None),
        store=SimpleNamespace(learning=SimpleNamespace(list_experiences=lambda limit=25: [])),
        experience_capture=SimpleNamespace(capture_from_task_outcome=lambda **kw: SimpleNamespace(experience_id="exp_fake_1", total_tokens=10)),
    )
    camp = LearningCampaignRecord(
        campaign_id="cmp_fake_1",
        title="No double retry",
        goal="Verify single retry layer",
        limits=CampaignLimits(max_retries_per_task=1, step_timeout_seconds=60.0),
        created_by="operator.test",
    )
    task_item = LearningCampaignTaskRecord(
        campaign_id="cmp_fake_1",
        department="reception",
        capability_id="reception_brief_triage",
        dedup_fingerprint="fp_no_double_retry",
        title="Test task",
        prompt="Test prompt",
        expected_outputs=["workspace/{task_id}/outputs/triage.md"],
        acceptance_criteria=["Pass"],
    )
    auth = TrustedAuthContext(
        actor_id="operator.test",
        actor_kind="human_operator",
        auth_source="test_fixture",
        authenticated=True,
        allowed_actions=["*"],
        allowed_tools=["*"],
    )
    outcome = execute_campaign_task_via_coordinator(fake_container, camp, task_item, auth)
    assert outcome.succeeded is True
    assert len(seen_requests) == 1
    assert seen_requests[0].safe_retry is False
    assert seen_requests[0].max_retries == 0


def test_learning_cli_flags_after_subcommand_and_background_polling(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Verify --api-url works after subcommand and train/resume poll background status."""
    from api import learning_cli

    calls: list[tuple[str, str, dict[str, Any] | None]] = []
    poll_state = {"gets": 0}

    def _fake_request(*, api_url: str, method: str, path: str, payload: dict[str, Any] | None = None, timeout: float = 180.0) -> Any:
        assert api_url == "http://127.0.0.1:8123"
        calls.append((method, path, payload))
        if method == "POST" and path == "/api/v1/learning/campaigns":
            return {"campaign": {"campaign_id": "cmp_poll_1", "status": "QUEUED"}}
        if method == "POST" and path.endswith("/start"):
            assert payload == {"execute_mode": "background", "max_tasks": 2}
            return {"accepted": True, "execute_mode": "background", "campaign": {"campaign_id": "cmp_poll_1", "status": "QUEUED"}}
        if method == "POST" and path.endswith("/resume"):
            assert payload == {"execute_mode": "background"}
            return {"accepted": True, "execute_mode": "background", "campaign": {"campaign_id": "cmp_poll_1", "status": "QUEUED"}}
        if method == "GET" and path == "/api/v1/learning/campaigns/cmp_poll_1":
            poll_state["gets"] += 1
            st = "RUNNING" if poll_state["gets"] == 1 else "COMPLETED"
            return {"campaign": {"campaign_id": "cmp_poll_1", "status": st}, "tasks": []}
        return {"ok": True}

    monkeypatch.setattr(learning_cli, "_api_request", _fake_request)
    monkeypatch.setattr(learning_cli.time, "sleep", lambda _s: None)

    assert run_cli(["assess", "--api-url", "http://127.0.0.1:8123"]) == 0
    _ = capsys.readouterr()

    assert run_cli(["train", "--api-url", "http://127.0.0.1:8123", "--max-tasks", "2", "--poll-interval", "0.1"]) == 0
    out_train = json.loads(capsys.readouterr().out)
    assert out_train["execute_mode"] == "background"
    assert out_train["campaign"]["status"] == "COMPLETED"
    assert poll_state["gets"] == 2

    poll_state["gets"] = 0
    assert run_cli(["resume", "cmp_poll_1", "--api-url", "http://127.0.0.1:8123", "--poll-interval", "0.1"]) == 0
    out_resume = json.loads(capsys.readouterr().out)
    assert out_resume["campaign"]["status"] == "COMPLETED"
    assert poll_state["gets"] == 2


def test_academic_knowledge_ingestion_track_and_collaboration_dag(tmp_path: Path) -> None:
    """Verify academic knowledge ingestion/dedup, academic_research wave track, and 3-step cross-dept collaboration DAG."""
    bridge = AntigravitySkillBridge(host_skill_roots=[])
    adapter = _DeterministicLearningAdapter(bridge)
    reg = EngineRegistry()
    reg.register_adapter(adapter, set_default_for_provider=True)
    c = build_application_container(
        _cfg(tmp_path),
        overrides=ApplicationOverrides(engine_registry=reg, run_process_reconciler_on_startup=True),
        now=datetime(2026, 12, 5, 14, 0, tzinfo=timezone.utc),
    )
    app = create_api_app(
        c,
        auth_resolver=LocalPolicyAuthResolver(api_token=None, actor_id="operator.alice"),
        owns_container=False,
    )
    client = TestClient(app)
    try:
        # 1. Ingest academic doc & verify deduplication + search
        doc_payload = {
            "department": "marketing",
            "title": "PRISMA 2020 Systematic Review Standard",
            "category": "standard",
            "content_markdown": "Follow PRISMA 2020 27-item checklist for structured evidence synthesis.",
            "tags": ["academic", "prisma"],
            "sources": ["https://www.prisma-statement.org/"],
        }
        r1 = client.post("/api/v1/learning/knowledge", json=doc_payload)
        assert r1.status_code == 201, r1.text
        assert r1.json()["created"] is True
        r2 = client.post("/api/v1/learning/knowledge", json=doc_payload)
        assert r2.status_code == 201
        assert r2.json()["created"] is False

        k_list = client.get("/api/v1/learning/knowledge?department=marketing")
        assert k_list.status_code == 200
        assert k_list.json()["total_hits"] >= 1

        # 2. Generate academic_research wave cleanly without fingerprint collision with standard track
        cmp_std = client.post(
            "/api/v1/learning/campaigns",
            json={
                "title": "Std Wave",
                "target_departments": ["marketing"],
                "max_tasks_per_wave": 1,
                "track": "standard",
            },
        )
        assert cmp_std.status_code == 201
        cmp_acad = client.post(
            "/api/v1/learning/campaigns",
            json={
                "title": "Academic Wave",
                "target_departments": ["marketing", "it"],
                "max_tasks_per_wave": 2,
                "track": "academic_research",
            },
        )
        assert cmp_acad.status_code == 201, cmp_acad.text
        acad_tasks = cmp_acad.json()["generated_tasks"]
        assert len(acad_tasks) == 2
        assert all(t["stage"] == "RESEARCH" for t in acad_tasks)
        assert all("Knowledge Vault" in t["prompt"] for t in acad_tasks)

        # 3. Execute 3-step collaboration DAG synchronously -> verifies Vault injection + 3 dept calls + COMPLETED
        col_resp = client.post(
            "/api/v1/learning/collaboration/run",
            json={"scenario": "research_pipeline", "execute_mode": "sync"},
        )
        assert col_resp.status_code == 201, col_resp.text
        col_data = col_resp.json()
        assert col_data["status"] == "COMPLETED"
        assert col_data["departments"] == ["reception", "marketing", "vault"]
        assert any("PRISMA 2020 Systematic Review Standard" in call["prompt"] for call in adapter.calls)
        assert any("[Upstream Deliverable Excerpt" in call["context"] for call in adapter.calls)
    finally:
        shutdown_application(c)


def test_learning_cli_ingest_doc_and_collaborate_commands(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Verify api.learning_cli ingest-doc and collaborate HTTP polling work cleanly."""
    from api import learning_cli

    seen_calls: list[tuple[str, str, dict[str, Any] | None]] = []
    task_polls = {"count": 0}

    def _fake_request(*, api_url: str, method: str, path: str, payload: dict[str, Any] | None = None, timeout: float = 180.0) -> Any:
        assert api_url == "http://127.0.0.1:8123"
        seen_calls.append((method, path, payload))
        if method == "POST" and path == "/api/v1/learning/knowledge":
            return {"created": True, "entry": {"knowledge_id": "knw_cli_1", **(payload or {})}}
        if method == "POST" and path == "/api/v1/learning/collaboration/run":
            return {"accepted": True, "execute_mode": "background", "task_id": "task_col_1", "status": "QUEUED"}
        if method == "GET" and path == "/api/v1/tasks/task_col_1":
            task_polls["count"] += 1
            return {"task_id": "task_col_1", "status": "RUNNING" if task_polls["count"] == 1 else "COMPLETED"}
        return {"ok": True}

    monkeypatch.setattr(learning_cli, "_api_request", _fake_request)
    monkeypatch.setattr(learning_cli.time, "sleep", lambda _s: None)

    assert (
        run_cli(
            [
                "ingest-doc",
                "--api-url",
                "http://127.0.0.1:8123",
                "--department",
                "it",
                "--title",
                "RFC 9457 Summary",
                "--content",
                "Standard problem details JSON object.",
                "--source-url",
                "https://www.rfc-editor.org/rfc/rfc9457.html",
            ]
        )
        == 0
    )
    out_ing = json.loads(capsys.readouterr().out)
    assert out_ing["entry"]["knowledge_id"] == "knw_cli_1"

    assert (
        run_cli(
            [
                "collaborate",
                "--scenario",
                "engineering_delivery",
                "--poll-interval",
                "0.1",
                "--api-url",
                "http://127.0.0.1:8123",
            ]
        )
        == 0
    )
    out_col = json.loads(capsys.readouterr().out)
    assert out_col["status"] == "COMPLETED"
    assert task_polls["count"] == 2
