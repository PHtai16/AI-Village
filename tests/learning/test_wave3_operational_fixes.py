"""Unit and integration tests verifying the 4 Wave 3 operational defect fixes."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient
import pytest

from api.app import create_api_app
from api.auth import LocalPolicyAuthResolver
from api.bootstrap import ApplicationOverrides, build_application_container, shutdown_application
from api.routes_learning import _build_department_knowledge_context
from core.governance.models import ApprovalPolicyContext, TrustedAuthContext
from core.learning.models import LearningExperienceRecord
from core.learning.skill_factory import DeterministicContractBenchmarkRunner
from core.learning.task_generator import COLLABORATION_SCENARIOS
from core.runtime.container_contracts import ApplicationConfig
from core.skills.models import (
    SkillCandidateRequest,
    SkillExecutionContract,
    SkillIOField,
    SkillRequirements,
    SkillTestCaseSpec,
)
from engines.connections import EngineConnectionRef
from engines.contract import EngineAdapter, EngineCapabilities, EnginePlatformKind, EngineRequest, EngineResult
from engines.registry import EngineRegistry
from storage.knowledge.models import KnowledgeCategory

REPO_ROOT = Path(__file__).resolve().parents[2]


class _MinimalAntigravityStub(EngineAdapter):
    """Lightweight offline Antigravity EngineAdapter stub for app container wiring."""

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
        raise NotImplementedError("Offline unit fixture should not execute CLI commands.")


def _op_auth() -> TrustedAuthContext:
    return TrustedAuthContext(
        actor_id="operator.alice",
        actor_kind="human_operator",
        auth_source="operator_session",
        authenticated=True,
        allowed_actions=["*"],
        allowed_tools=["*"],
    )


def _utc(hour: int, minute: int = 0) -> datetime:
    return datetime(2026, 12, 5, hour, minute, tzinfo=timezone.utc)


def _cfg(tmp_path: Path, name: str) -> ApplicationConfig:
    return ApplicationConfig(
        db_path=tmp_path / f"{name}.db",
        workspace_root=tmp_path / f"{name}_ws",
        output_root=tmp_path / f"{name}_out",
        managed_temp_root=tmp_path / f"{name}_tmp",
        runtime_dir=tmp_path / f"{name}_rt",
        agents_dir=REPO_ROOT / "agents",
    )


@pytest.fixture()
def app_bundle(tmp_path: Path) -> Any:
    """Build an isolated ApplicationContainer + TestClient without mutating workspace DB."""
    reg = EngineRegistry()
    reg.register_adapter(_MinimalAntigravityStub(), set_default_for_provider=True)
    container = build_application_container(_cfg(tmp_path, "w3_fixes"), overrides=ApplicationOverrides(engine_registry=reg))
    app = create_api_app(container, auth_resolver=LocalPolicyAuthResolver(api_token=None), owns_container=False)
    try:
        with TestClient(app) as client:
            yield container, client
    finally:
        shutdown_application(container)


def _seed_pending_skill_proposal(
    container: Any,
    skill_id: str,
    *,
    capability_id: str = "service_docx_report_delivery",
) -> tuple[str, str, str]:
    """Seed two verified experiences, extract, and benchmark a candidate returning (skill_id, proposal_id, approval_id)."""
    auth = _op_auth()
    container.capability_registry.ensure_seeded(timestamp=_utc(9, 0))
    for idx in range(2):
        container.store.learning.upsert_experience(
            LearningExperienceRecord(
                idempotency_key=f"seed:{skill_id}:{idx}",
                task_id=f"tsk_{skill_id}_{idx}",
                department="service",
                agent_ids=["service.delivery_coordinator"],
                classification="SUCCESSFUL",
                task_status="COMPLETED",
                qa_status="VERIFIED_PASS",
                capability_tags=[capability_id],
                summary=f"Completed {capability_id} cleanly #{idx}.",
                lessons=[f"Apply strict OOXML header and SHA-256 verification step #{idx}."],
                created_at=_utc(9, 1 + idx),
            )
        )
    cands = container.skill_factory.extract_candidates_from_patterns(
        auth_context=auth,
        min_occurrences=2,
        department="service",
        max_candidates=5,
        timestamp=_utc(9, 5),
    )
    target = next(c for c in cands if c.skill_id == skill_id)
    _, _, prop = container.skill_factory.run_technical_and_qa_pipeline(
        skill_id=target.skill_id,
        version=target.version,
        auth_context=auth,
        transfer_score=0.92,
        timestamp=_utc(9, 6),
    )
    assert prop.approval_id is not None
    return target.skill_id, prop.proposal_id, prop.approval_id


# ---------------------------------------------------------------------------
# Fix #1: Single-step skill.activate settlement in /approvals/{id}/decide
# ---------------------------------------------------------------------------


def test_decide_approval_approved_auto_activates_and_consumes_skill(app_bundle: Any) -> None:
    """Approving a skill.activate request immediately activates, points, and consumes the approval."""
    container, client = app_bundle
    skill_id, prop_id, apr_id = _seed_pending_skill_proposal(container, "skill_service_docx_report_delivery")

    resp = client.post(
        f"/api/v1/approvals/{apr_id}/decide",
        json={"decision": "APPROVED", "reason": "Verified QA benchmark pass."},
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["status"] == "CONSUMED"
    assert body["consumed_at"] is not None
    assert body["skill_activation"] == {
        "skill_id": skill_id,
        "version": "1.0.0",
        "proposal_id": prop_id,
        "lifecycle_status": "APPROVED",
        "active_version": "1.0.0",
    }

    pkg = container.skill_service.get_package(skill_id, "1.0.0")
    ptr = container.skill_service.get_active_pointer(skill_id)
    assert pkg is not None and pkg.lifecycle_status == "APPROVED"
    assert ptr is not None and ptr.active_version == "1.0.0"

    dup = client.post(
        f"/api/v1/skills/{skill_id}/1.0.0/activate",
        json={"proposal_id": prop_id, "approval_id": apr_id},
    )
    assert dup.status_code == 409, dup.text


def test_decide_approval_rejected_rejects_skill_package_and_closes_proposal(app_bundle: Any) -> None:
    """Rejecting a skill.activate request transitions the skill package to REJECTED and closes the proposal."""
    container, client = app_bundle
    skill_id, prop_id, apr_id = _seed_pending_skill_proposal(container, "skill_service_docx_report_delivery")

    resp = client.post(
        f"/api/v1/approvals/{apr_id}/decide",
        json={"decision": "REJECTED", "reason": "Stalled trace or insufficient evidence."},
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["status"] == "REJECTED"
    assert body["skill_activation"] == {
        "skill_id": skill_id,
        "version": "1.0.0",
        "proposal_id": prop_id,
        "lifecycle_status": "REJECTED",
        "active_version": None,
    }

    pkg = container.skill_service.get_package(skill_id, "1.0.0")
    prop = container.skill_service._repo.get_activation_proposal(prop_id)
    assert pkg is not None and pkg.lifecycle_status == "REJECTED"
    assert prop is not None and prop.proposal_status == "REJECTED"


def test_decide_approval_auto_execute_false_preserves_two_step_flow(app_bundle: Any) -> None:
    """Passing auto_execute=False leaves approval APPROVED (unconsumed) until /activate is called."""
    container, client = app_bundle
    skill_id, prop_id, apr_id = _seed_pending_skill_proposal(container, "skill_service_docx_report_delivery")

    resp = client.post(
        f"/api/v1/approvals/{apr_id}/decide",
        json={"decision": "APPROVED", "reason": "Defer manual activation step.", "auto_execute": False},
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["status"] == "APPROVED"
    assert "skill_activation" not in body

    pkg = container.skill_service.get_package(skill_id, "1.0.0")
    assert pkg is not None and pkg.lifecycle_status == "UNDER_REVIEW"

    act = client.post(
        f"/api/v1/skills/{skill_id}/1.0.0/activate",
        json={"proposal_id": prop_id, "approval_id": apr_id},
    )
    assert act.status_code == 200, act.text
    assert act.json()["package"]["lifecycle_status"] == "APPROVED"


def test_decide_approval_restricted_actor_handles_settlement_error_gracefully(
    app_bundle: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """When skill settlement raises SkillIntegrityError, approval stays APPROVED and error is redacted."""
    container, client = app_bundle
    skill_id, _, apr_id = _seed_pending_skill_proposal(container, "skill_service_docx_report_delivery")

    def _fail_activation(*_args: Any, **_kwargs: Any) -> Any:
        from core.skills.models import SkillIntegrityError

        raise SkillIntegrityError(
            "PROPOSAL_PACKAGE_SHA_MISMATCH",
            "Package mismatch while loading sk-proj-fakeSecretKeyForUnitTestingOnly1234567890.",
        )

    monkeypatch.setattr(container.skill_service, "activate_skill_version", _fail_activation)
    resp = client.post(
        f"/api/v1/approvals/{apr_id}/decide",
        json={"decision": "APPROVED", "reason": "Approve even if activation integrity check fails."},
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["status"] == "APPROVED"
    assert "skill_activation_error" in body
    assert body["skill_activation_error"]["error_code"] == "PROPOSAL_PACKAGE_SHA_MISMATCH"
    assert "sk-proj-" not in body["skill_activation_error"]["message"]
    pkg = container.skill_service.get_package(skill_id, "1.0.0")
    assert pkg is not None and pkg.lifecycle_status == "UNDER_REVIEW"


def test_decide_approval_non_skill_action_leaves_response_untouched(app_bundle: Any) -> None:
    """Non-skill approvals return the standard ApprovalDecision payload with no skill_activation field."""
    container, client = app_bundle
    ts = datetime.now(timezone.utc)
    master = TrustedAuthContext(
        actor_id="core.master",
        actor_kind="master_agent",
        auth_source="test_fixture",
        authenticated=True,
        allowed_actions=["*"],
    )
    apr = container.approval_service.create_approval_request(
        requester=master,
        action="files.delete",
        target_resource="task:non_skill_test",
        task_id=None,
        run_id=None,
        request_fingerprint="b" * 64,
        policy_snapshot=ApprovalPolicyContext(
            matched_rule_ids=["gov.require_approval_sensitive_admin_ops"],
            rule_versions={"gov.require_approval_sensitive_admin_ops": "1.0.0"},
            reason_code="REQUIRE_APPROVAL",
        ),
        risk_summary="Approve non-skill delete test action.",
        requested_at=ts,
    )
    resp = client.post(
        f"/api/v1/approvals/{apr.approval_id}/decide",
        json={"decision": "APPROVED", "reason": "Non-skill action approved cleanly."},
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["status"] == "APPROVED"
    assert "skill_activation" not in body
    assert "skill_activation_error" not in body


# ---------------------------------------------------------------------------
# Fix #2: Curated academic Vault prioritization over "Exp: ..." logs
# ---------------------------------------------------------------------------


def _record_knowledge(
    container: Any,
    *,
    department: str,
    title: str,
    category: KnowledgeCategory,
    content: str,
    sources: list[str] | None = None,
    tags: list[str] | None = None,
    ts: datetime,
) -> None:
    container.evidence_vault.record_knowledge(
        auth_context=_op_auth(),
        title=title,
        category=category,
        content_markdown=content,
        timestamp=ts,
        access_scope="global",
        department=department,
        tags=tags or [department],
        metadata={"sources": sources} if sources else {},
        approval_status="APPROVED",
    )


def test_vault_context_prioritizes_curated_standards_over_experience_logs(app_bundle: Any) -> None:
    """Alphabetically earlier 'Exp: ...' summaries never crowd out curated academic/standard briefs."""
    container, _ = app_bundle
    _record_knowledge(
        container,
        department="it",
        title="Exp: it (task_001)",
        category="deliverable_summary",
        content="Task finished with generic log.",
        ts=_utc(10, 5),
    )
    _record_knowledge(
        container,
        department="it",
        title="Exp: it (task_002)",
        category="deliverable_summary",
        content="Another experience log summary.",
        ts=_utc(10, 6),
    )
    _record_knowledge(
        container,
        department="it",
        title="OpenAPI 3.1 & Contract-First REST API Governance",
        category="standard",
        content="OpenAPI Specification 3.1 aligns with JSON Schema Draft 2020-12.",
        sources=["https://spec.openapis.org/oas/latest.html"],
        tags=["openapi", "rest", "contract"],
        ts=_utc(10, 1),
    )
    _record_knowledge(
        container,
        department="it",
        title="SQLite Query Optimizer & Pytest Parametrized Testing",
        category="standard",
        content="SQLite EXPLAIN QUERY PLAN and pytest parametrize practices.",
        sources=["https://www.sqlite.org/optoverview.html"],
        tags=["sqlite", "pytest"],
        ts=_utc(10, 2),
    )

    ctx = _build_department_knowledge_context(
        container,
        "it",
        _op_auth(),
        limit=2,
        topic_hint="it_api_contract_design REST API OpenAPI contract",
    )
    assert "OpenAPI 3.1 & Contract-First REST API Governance" in ctx
    assert "SQLite Query Optimizer & Pytest Parametrized Testing" in ctx
    assert "Exp: it (" not in ctx
    # Topic overlap puts OpenAPI ahead of SQLite when topic_hint mentions REST / OpenAPI
    assert ctx.index("OpenAPI 3.1") < ctx.index("SQLite Query Optimizer")


def test_vault_context_falls_back_to_deliverable_summary_when_no_curated_exists(app_bundle: Any) -> None:
    """When a department only has deliverable_summary entries, Vault context returns them gracefully."""
    container, _ = app_bundle
    _record_knowledge(
        container,
        department="hr",
        title="Exp: hr (task_fallback)",
        category="deliverable_summary",
        content="Fallback operational summary for HR onboarding.",
        ts=_utc(11, 0),
    )
    ctx = _build_department_knowledge_context(container, "hr", _op_auth(), limit=2)
    assert "Exp: hr (task_fallback)" in ctx


# ---------------------------------------------------------------------------
# Fix #3: Verified-only extraction, stalled benchmark rejection & scenario ID
# ---------------------------------------------------------------------------


def test_extract_candidates_ignores_failed_partial_or_unverified_experiences(app_bundle: Any) -> None:
    """Repeated FAILED, PARTIAL, or UNVERIFIED executions never produce capability skill candidates."""
    container, _ = app_bundle
    container.capability_registry.ensure_seeded(timestamp=_utc(9, 0))
    bad_rows = [
        ("FAILED", "FAILED", "UNKNOWN", "TIMED_OUT: streaming timed out after 120s."),
        ("PARTIAL", "FAILED", "UNKNOWN", "PROVIDER_ERROR: print timeout after 2m0s"),
        ("SUCCESSFUL", "COMPLETED", "UNVERIFIED", "Completed without QA verification."),
    ]
    for idx, (cls_name, t_status, qa_status, lesson) in enumerate(bad_rows):
        container.store.learning.upsert_experience(
            LearningExperienceRecord(
                idempotency_key=f"bad:exp:{idx}",
                task_id=f"tsk_bad_{idx}",
                department="service",
                agent_ids=["service.doc_intelligence"],
                classification=cls_name,  # type: ignore[arg-type]
                task_status=t_status,
                qa_status=qa_status,
                capability_tags=["cross_dept_multi_step_delivery"],
                summary="Stalled or unverified execution.",
                lessons=[f"Task stalled ({lesson})"],
                created_at=_utc(9, 10 + idx),
            )
        )

    cands = container.skill_factory.extract_candidates_from_patterns(
        auth_context=_op_auth(),
        min_occurrences=2,
        department="service",
        max_candidates=5,
        timestamp=_utc(9, 20),
    )
    assert not any(c.skill_id == "skill_cross_dept_multi_step_delivery" for c in cands)


def test_extract_candidates_filters_stalled_lessons_from_verified_clusters(app_bundle: Any) -> None:
    """Only SUCCESSFUL + COMPLETED + VERIFIED_PASS experiences qualify and stalled lesson text is excluded."""
    container, _ = app_bundle
    container.capability_registry.ensure_seeded(timestamp=_utc(9, 0))
    # Insert 2 verified passes plus 1 failed stalled run on the same capability
    for idx in range(2):
        container.store.learning.upsert_experience(
            LearningExperienceRecord(
                idempotency_key=f"good:exp:{idx}",
                task_id=f"tsk_good_{idx}",
                department="it",
                agent_ids=["it.artifact_worker"],
                classification="SUCCESSFUL",
                task_status="COMPLETED",
                qa_status="VERIFIED_PASS",
                capability_tags=["it_api_contract_design"],
                summary="Verified API schema deliverable.",
                lessons=["Validate Pydantic v2 extra='forbid' at API boundaries."],
                created_at=_utc(9, 1 + idx),
            )
        )
    container.store.learning.upsert_experience(
        LearningExperienceRecord(
            idempotency_key="bad:extra:1",
            task_id="tsk_bad_extra",
            department="it",
            agent_ids=["it.artifact_worker"],
            classification="FAILED",
            task_status="FAILED",
            qa_status="UNKNOWN",
            capability_tags=["it_api_contract_design"],
            summary="Timed out.",
            lessons=["Task stalled (TIMED_OUT: streaming timed out after 120s)"],
            created_at=_utc(9, 4),
        )
    )

    cands = container.skill_factory.extract_candidates_from_patterns(
        auth_context=_op_auth(),
        min_occurrences=2,
        department="it",
        max_candidates=5,
        timestamp=_utc(9, 10),
    )
    target = next(c for c in cands if c.skill_id == "skill_it_api_contract_design")
    assert "2 verified executions" in target.frontmatter.description
    assert all("stalled" not in s.lower() and "timed out" not in s.lower() for s in target.contract.execution_steps)


def test_benchmark_runner_rejects_candidate_containing_stalled_steps(tmp_path: Path) -> None:
    """DeterministicContractBenchmarkRunner fails arm B when execution_steps embed timeout/stalled text."""
    reg = EngineRegistry()
    reg.register_adapter(_MinimalAntigravityStub(), set_default_for_provider=True)
    c = build_application_container(_cfg(tmp_path, "w3_bm_stalled"), overrides=ApplicationOverrides(engine_registry=reg))
    try:
        now = _utc(10, 0)
        pkg = c.skill_service.create_candidate(
            SkillCandidateRequest(
                skill_id="skill_stalled_sample",
                name="Stalled Sample",
                version="1.0.0",
                description="Sample skill accidentally containing timeout text.",
                category="code_engineering",
                author="operator.alice",
                maintainer="process",
                requirements=SkillRequirements(tools=[], dependencies=[]),
                contract=SkillExecutionContract(
                    purpose_and_scope="Testing stalled guard.",
                    triggers=["When testing stalled step guard."],
                    anti_triggers=["Never use in production."],
                    inputs=[SkillIOField(name="brief", data_type="string", description="Input brief.")],
                    outputs=[SkillIOField(name="out", data_type="file_path", description="Output path.")],
                    execution_steps=[
                        "Read brief.",
                        "Task stalled (PROVIDER_ERROR: [cli] print timeout after 2m0s); simplify step.",
                        "Write deliverable.",
                    ],
                    security_and_permissions=["Write only to outputs."],
                    definition_of_done=["Verified output on disk."],
                    evidence_requirements=["SHA-256 hash."],
                    error_handling=["Fail closed on invalid inputs."],
                ),
                risk_level="medium",
                risks=["Modifies operational workflow procedures; requires operator approval."],
                modifies_sensitive_workflow=True,
                test_cases=[
                    SkillTestCaseSpec(
                        case_id="happy_1",
                        case_kind="happy_path",
                        description="Happy path check.",
                        expected_outcome="Clean output.",
                    ),
                    SkillTestCaseSpec(
                        case_id="fail_1",
                        case_kind="failure_case",
                        description="Failure path check.",
                        expected_outcome="Fail closed.",
                    ),
                ],
                submit_as_candidate=True,
                timestamp=now,
            ),
            auth_context=_op_auth(),
        )
        runner = DeterministicContractBenchmarkRunner()
        res_b = runner.execute_fixture_arm(package=pkg, case=pkg.test_cases[0], arm="B_SKILL")
        assert res_b.passed is False
        assert "stalled" in res_b.notes.lower()
    finally:
        shutdown_application(c)


def test_collaboration_scenarios_reference_valid_registered_capabilities(app_bundle: Any) -> None:
    """Every COLLABORATION_SCENARIOS capability_id resolves to a seeded CapabilityRegistry record."""
    container, _ = app_bundle
    container.capability_registry.ensure_seeded(timestamp=_utc(9, 0))
    assert COLLABORATION_SCENARIOS["governance_optimization"]["capability_id"] == "complex_conflict_resolution"
    for scenario_id, spec in COLLABORATION_SCENARIOS.items():
        cap = container.capability_registry.get_capability(spec["capability_id"])
        assert cap is not None, f"Scenario '{scenario_id}' references unknown capability '{spec['capability_id']}'"


# ---------------------------------------------------------------------------
# Fix #4: Capability recommendation prioritizes unverified gaps over VERIFIED
# ---------------------------------------------------------------------------


def test_recommend_next_capabilities_prioritizes_missing_and_in_progress_over_verified(app_bundle: Any) -> None:
    """Higher-level MISSING_SKILL/IN_PROGRESS targets rank ahead of already-VERIFIED L1 items."""
    container, _ = app_bundle
    reg = container.capability_registry
    reg.ensure_seeded(timestamp=_utc(8, 0))

    reg.run_initial_assessment(auth_context=_op_auth(), timestamp=_utc(8, 1))

    # Fresh assessed registry starts at Level 1 MISSING_SKILL targets
    initial_it = reg.recommend_next_capabilities(departments=["it"], limit=3)
    assert initial_it[0].capability_id == "file_workspace_handling"
    assert initial_it[0].level == 1
    assert initial_it[0].status == "MISSING_SKILL"

    # Verify L1 file_workspace_handling -> L2 MISSING_SKILL with satisfied prereqs should overtake it!
    reg.record_practice_outcome(
        capability_id="file_workspace_handling",
        succeeded=True,
        verified=True,
        score=1.0,
        timestamp=_utc(8, 10),
    )
    updated_it = reg.recommend_next_capabilities(departments=["it"], limit=4)
    assert updated_it[0].capability_id == "it_python_pytest_authoring"
    assert updated_it[0].status == "MISSING_SKILL"
    assert "file_workspace_handling" not in [c.capability_id for c in updated_it]
    all_it = reg.recommend_next_capabilities(departments=["it"], limit=7)
    assert all_it[-1].capability_id == "file_workspace_handling"
    assert all_it[-1].status == "VERIFIED"

    # Once every unverified IT target is verified (or marked MISSING_TOOL), VERIFIED revisits naturally
    for cid in (
        "it_python_pytest_authoring",
        "it_api_contract_design",
        "it_debugging_root_cause",
        "it_sqlite_schema_query",
        "it_reliability_recovery",
    ):
        reg.record_practice_outcome(
            capability_id=cid,
            succeeded=True,
            verified=True,
            score=1.0,
            timestamp=_utc(8, 20),
        )
    # Mark last IT gap as MISSING_TOOL -> must remain excluded!
    infra = reg.get_capability("it_infra_diagnostics")
    assert infra is not None
    container.store.learning.upsert_capability(
        infra.model_copy(update={"status": "MISSING_TOOL", "gap_reason": "TOOL_GAP", "updated_at": _utc(8, 25)})
    )
    fallback_it = reg.recommend_next_capabilities(departments=["it"], limit=6)
    ids = [c.capability_id for c in fallback_it]
    assert "it_infra_diagnostics" not in ids
    assert "file_workspace_handling" in ids


# ---------------------------------------------------------------------------
# Fix #5 (Post-Wave-3 Incident Diagnosis): 240s Worker Timeout Ceiling
# ---------------------------------------------------------------------------


def test_role_and_specialist_manifests_raise_timeout_to_600_preserving_zero_tools() -> None:
    """Master, all 9 role YAMLs, and 13 R1 specialists declare timeout_seconds=600 while keeping tools.allowed=[]."""
    import json
    from core.agents.loader import load_agent_manifest_file

    master_manifest = load_agent_manifest_file(
        REPO_ROOT / "agents" / "master" / "agent.yaml",
        allowed_root=REPO_ROOT / "agents",
    )
    assert master_manifest.limits.timeout_seconds == 600
    assert master_manifest.tools.allowed == []

    role_paths = sorted((REPO_ROOT / "agents" / "roles").glob("*/agent.yaml"))
    assert len(role_paths) == 9
    for path in role_paths:
        manifest = load_agent_manifest_file(path, allowed_root=REPO_ROOT / "agents")
        assert manifest.limits.timeout_seconds == 600, f"{path} expected 600s"
        assert manifest.tools.allowed == [], f"{path} mutated tools.allowed unexpectedly"

    roster_path = REPO_ROOT / "engines" / "antigravity" / "specialist_roster_r1.json"
    raw_specialists = json.loads(roster_path.read_text(encoding="utf-8"))
    assert len(raw_specialists) == 13
    for spec in raw_specialists:
        assert spec["limits"]["timeout_seconds"] == 600
        assert spec["tools"]["allowed"] == []


def test_execute_campaign_task_and_api_default_honor_600s_timeout_ceiling(app_bundle: Any) -> None:
    """Campaign API defaults to 600s and coordinator honors 600s while clamping above manifest cap."""
    from api.routes_learning import execute_campaign_task_via_coordinator
    from core.learning.models import CampaignLimits, LearningCampaignRecord, LearningCampaignTaskRecord
    from core.runtime.coordinator import PipelineExecutionResult

    container, client = app_bundle
    # 1. Default POST /learning/campaigns uses 600s step_timeout_seconds
    created = client.post(
        "/api/v1/learning/campaigns",
        json={
            "title": "Timeout Default Check",
            "target_departments": ["it"],
            "auto_generate_wave": False,
        },
    )
    assert created.status_code == 201, created.text
    assert created.json()["campaign"]["limits"]["step_timeout_seconds"] == 600.0

    # 2. Campaign executor passes 600s through and clamps 1200s down to manifest 600s
    seen_timeouts: list[float] = []

    class _SpyCoord:
        def execute_pipeline(self, req: Any) -> PipelineExecutionResult:
            seen_timeouts.append(float(req.timeout_seconds))
            return PipelineExecutionResult(
                task_id="task_spy_600",
                run_id="run_spy_600",
                correlation_id="corr-spy-600",
                task_status="COMPLETED",
                qa_status="VERIFIED_PASS",
                artifact_ids=[],
            )

    container.coordinator = _SpyCoord()
    for requested_s in (600.0, 1200.0):
        camp = LearningCampaignRecord(
            campaign_id=f"cmp_spy_{int(requested_s)}",
            title="Spy Campaign",
            goal="Verify timeout clamping.",
            target_departments=["it"],
            limits=CampaignLimits(step_timeout_seconds=requested_s),
            created_by="operator.alice",
        )
        t_item = LearningCampaignTaskRecord(
            campaign_task_id=f"ctk_spy_{int(requested_s)}",
            campaign_id=camp.campaign_id,
            department="it",
            capability_id="it_debugging_root_cause",
            dedup_fingerprint=f"fp_spy_{int(requested_s)}",
            title="Spy IT task",
            prompt="Reply cleanly.",
        )
        execute_campaign_task_via_coordinator(container, camp, t_item, _op_auth())

    assert seen_timeouts == [600.0, 600.0]


def test_timeout_schema_ceiling_3600_and_coordinator_honors_manifest_limit(tmp_path: Path) -> None:
    """Schemas accept up to 3600s and coordinator honors a 900s manifest limit without clamping to 120s/600s."""
    from pydantic import ValidationError
    from core.agents.loader import load_agent_manifest_file
    from core.learning.models import CampaignLimits
    from core.runtime.pipeline import PipelineExecutionRequest, PipelineStepInput
    from engines.antigravity.models import AntigravityStreamRequest
    from engines.contract import EngineTelemetry

    auth = _op_auth()
    assert PipelineExecutionRequest(prompt="Check default timeout", auth_context=auth).timeout_seconds == 600.0
    assert PipelineExecutionRequest(prompt="Max timeout", timeout_seconds=3600.0, auth_context=auth).timeout_seconds == 3600.0
    assert EngineRequest(prompt="Max engine timeout", timeout_seconds=3600).timeout_seconds == 3600
    assert AntigravityStreamRequest(prompt="Max stream timeout", workspace_path=str(tmp_path), timeout_seconds=3600).timeout_seconds == 3600
    assert CampaignLimits(step_timeout_seconds=3600.0).step_timeout_seconds == 3600.0

    with pytest.raises(ValidationError):
        PipelineExecutionRequest(prompt="Too high", timeout_seconds=3601.0, auth_context=auth)
    with pytest.raises(ValidationError):
        EngineRequest(prompt="Too high", timeout_seconds=3601)
    with pytest.raises(ValidationError):
        AntigravityStreamRequest(prompt="Too high", workspace_path=str(tmp_path), timeout_seconds=3601)
    with pytest.raises(ValidationError):
        CampaignLimits(step_timeout_seconds=3601.0)

    class _CaptureStub(_MinimalAntigravityStub):
        def __init__(self) -> None:
            self.calls: list[EngineRequest] = []

        def execute(self, request: EngineRequest, *, connection: EngineConnectionRef | None = None, on_event: Any = None) -> EngineResult:
            self.calls.append(request)
            now = datetime.now(timezone.utc)
            if request.workspace_path:
                ws = Path(request.workspace_path)
                ws.mkdir(parents=True, exist_ok=True)
                (ws / "out.md").write_text("# Deliverable\n\nVerified 900s limit.\n", encoding="utf-8")
            return EngineResult(
                request_id=request.request_id,
                provider_id="antigravity",
                adapter_id="antigravity_cli",
                connection_id=connection.connection_id if connection else "default_antigravity",
                platform_kind="agent_execution_platform",
                status="SUCCEEDED",
                response_text="Completed with 900s manifest budget.",
                started_at=now,
                finished_at=now,
                duration_ms=5,
                telemetry=EngineTelemetry(
                    duration_ms=5,
                    telemetry_status="UNAVAILABLE_FROM_PROVIDER",
                    telemetry_source="unavailable",
                ),
            )

    stub = _CaptureStub()
    reg = EngineRegistry()
    reg.register_adapter(stub, set_default_for_provider=True)
    container = build_application_container(_cfg(tmp_path, "manifest_900"), overrides=ApplicationOverrides(engine_registry=reg))
    try:
        base_manifest = load_agent_manifest_file(
            REPO_ROOT / "agents" / "roles" / "it_artifact_worker" / "agent.yaml",
            allowed_root=REPO_ROOT / "agents",
        )
        long_manifest = base_manifest.model_copy(
            update={
                "id": "it.long_specialist",
                "capabilities": base_manifest.capabilities.model_copy(update={"skills": ["long_running_deep_audit"]}),
                "limits": base_manifest.limits.model_copy(update={"timeout_seconds": 900}),
            }
        )
        container.agent_registry.register_agent(
            long_manifest,
            auth_context=auth,
            timestamp=_utc(10, 0),
            initial_status="ACTIVE",
        )
        res = container.coordinator.execute_pipeline(
            PipelineExecutionRequest(
                prompt="Run 900s step without explicit timeout override",
                title="Manifest 900s Precedence",
                steps=[
                    PipelineStepInput(
                        step_id="step_900",
                        title="Long 900s step",
                        description="Produce workspace/{task_id}/outputs/out.md cleanly.",
                        required_capabilities=["long_running_deep_audit"],
                        expected_outputs=["workspace/{task_id}/outputs/out.md"],
                        allowed_write_paths=["workspace/{task_id}/outputs/out.md"],
                        acceptance_criteria=["Output exists cleanly."],
                        proposed_agent_ids=["it.long_specialist"],
                    )
                ],
                required_outputs=["workspace/{task_id}/outputs/out.md"],
                acceptance_criteria=["Output exists cleanly."],
                auto_plan=False,
                orchestration_mode="fast",
                auth_context=auth,
            )
        )
        assert res.task_status == "COMPLETED"
        assert len(stub.calls) == 1
        assert stub.calls[0].timeout_seconds == 900
    finally:
        shutdown_application(container)


def test_coordinator_persists_completed_checklist_item_on_partial_wave_failure(tmp_path: Path) -> None:
    """Step 1 checklist progress and artifact evidence persist even when step 2 fails or times out."""
    from core.runtime.pipeline import PipelineExecutionRequest, PipelineStepInput
    from engines.contract import EngineError, EngineTelemetry

    class _PartialFailStub(_MinimalAntigravityStub):
        def __init__(self) -> None:
            self.call_count = 0

        def execute(self, request: EngineRequest, *, connection: EngineConnectionRef | None = None, on_event: Any = None) -> EngineResult:
            self.call_count += 1
            now = datetime.now(timezone.utc)
            if "step_01" in request.prompt or "Step 1" in request.prompt:
                if request.workspace_path:
                    ws = Path(request.workspace_path)
                    ws.mkdir(parents=True, exist_ok=True)
                    (ws / "step_01.md").write_text("# Step 1 OK\n", encoding="utf-8")
                return EngineResult(
                    request_id=request.request_id,
                    provider_id="antigravity",
                    adapter_id="antigravity_cli",
                    connection_id=connection.connection_id if connection else "default_antigravity",
                    platform_kind="agent_execution_platform",
                    status="SUCCEEDED",
                    response_text="Step 1 done cleanly.",
                    started_at=now,
                    finished_at=now,
                    duration_ms=5,
                    telemetry=EngineTelemetry(
                        duration_ms=5,
                        telemetry_status="UNAVAILABLE_FROM_PROVIDER",
                        telemetry_source="unavailable",
                    ),
                )
            return EngineResult(
                request_id=request.request_id,
                provider_id="antigravity",
                adapter_id="antigravity_cli",
                connection_id=connection.connection_id if connection else "default_antigravity",
                platform_kind="agent_execution_platform",
                status="TIMED_OUT",
                started_at=now,
                finished_at=now,
                duration_ms=10,
                telemetry=EngineTelemetry(
                    duration_ms=10,
                    telemetry_status="UNAVAILABLE_FROM_PROVIDER",
                    telemetry_source="unavailable",
                ),
                error=EngineError(
                    error_code="TIMED_OUT",
                    message="Simulated step 2 timeout.",
                    retryable=False,
                    error_source="provider",
                ),
            )

    reg = EngineRegistry()
    reg.register_adapter(_PartialFailStub(), set_default_for_provider=True)
    container = build_application_container(_cfg(tmp_path, "partial_chk"), overrides=ApplicationOverrides(engine_registry=reg))
    auth = _op_auth()
    try:
        res = container.coordinator.execute_pipeline(
            PipelineExecutionRequest(
                prompt="Run partial failure checklist preservation test",
                title="Partial Checklist Preservation",
                steps=[
                    PipelineStepInput(
                        step_id="step_01",
                        title="Step 1 Succeeds",
                        description="Write step_01.md",
                        required_capabilities=["workspace_artifact_authoring"],
                        expected_outputs=["workspace/{task_id}/outputs/step_01.md"],
                        allowed_write_paths=["workspace/{task_id}/outputs/step_01.md"],
                        acceptance_criteria=["step_01.md created"],
                        proposed_agent_ids=["it.artifact_worker"],
                        safe_retry=True,
                    ),
                    PipelineStepInput(
                        step_id="step_02",
                        title="Step 2 Times Out",
                        description="Simulate timeout on step 2",
                        required_capabilities=["independent_qa_verification"],
                        expected_outputs=["workspace/{task_id}/outputs/step_02.md"],
                        allowed_write_paths=["workspace/{task_id}/outputs/step_02.md"],
                        acceptance_criteria=["step_02.md created"],
                        proposed_agent_ids=["qa.verification_auditor"],
                        safe_retry=True,
                    ),
                ],
                required_outputs=["workspace/{task_id}/outputs/step_01.md", "workspace/{task_id}/outputs/step_02.md"],
                acceptance_criteria=["Complete both steps"],
                auto_plan=False,
                orchestration_mode="team",
                safe_retry=True,
                max_retries=0,
                auth_context=auth,
            )
        )
        assert res.task_status == "FAILED"
        items = sorted(container.store.metadata.list_checklist_items(res.task_id), key=lambda x: x.order)
        assert len(items) == 2
        assert items[0].status == "COMPLETED"
        assert items[0].evidence_reference is not None
        assert items[0].evidence_reference.startswith("art_")
        assert items[0].completed_at is not None
        assert items[1].status == "PENDING"
    finally:
        shutdown_application(container)
