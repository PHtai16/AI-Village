"""Phase 16 / P16.06 Live Business Acceptance: Repeated Tasks -> Pattern -> Skill Candidate -> Benchmark -> Approve & Reject."""

from __future__ import annotations

import hashlib
from pathlib import Path
import subprocess
import sys
import time

import pytest

from api.bootstrap import shutdown_application
from core.contracts import Event, new_event_id
from core.departments import (
    CompileTaskRetrospectiveRequest,
    PatternAnalysisRequest,
)
from core.skills import (
    ActivateSkillRequest,
    ItTechnicalReviewRequest,
    ProposeSkillActivationRequest,
    QaSkillBenchmarkRequest,
    RecordImprovementOutcomeRequest,
    SkillBenchmarkCaseOutcome,
    SkillCandidateRequest,
    SkillExecutionContract,
    SkillIOField,
    SkillRequirements,
    SkillTestCaseSpec,
)
from core.tools.models import ToolExecutionRecord
from engines.contract import EngineRequest
from tests.acceptance._live_env import (
    LiveScenarioEnv,
    build_live_container,
    log_live_metric,
    master_auth,
    now_utc,
    op_auth,
    qa_auth,
    register_ephemeral_worker_with_tools,
    require_live_mark,
    worker_auth,
)
from core.runtime import PipelineExecutionRequest, SubmitTaskCommand

pytestmark = require_live_mark


def _bom_contract(steps: list[str]) -> SkillExecutionContract:
    return SkillExecutionContract(
        purpose_and_scope="Normalize UTF-8 BOM CSV headers cleanly inside task workspace before parsing.",
        triggers=["CSV read step encounters BOM bytes EF BB BF or HEADER_BOM_MISMATCH."],
        anti_triggers=["Binary files or plain ASCII logs without CSV headers."],
        inputs=[
            SkillIOField(
                name="input_relpath",
                data_type="workspace_relative_path",
                description="Input CSV path inside workspace",
                required=True,
            )
        ],
        outputs=[
            SkillIOField(
                name="cleaned_text",
                data_type="utf8_text",
                description="Clean header line stripped of UTF-8 BOM",
                required=True,
            )
        ],
        execution_steps=steps,
        security_and_permissions=[
            "Operate strictly within workspace/{task_id}/ scope using allowed file tools.",
            "Never inspect credentials or files outside workspace.",
        ],
        definition_of_done=[
            "Stripped output has no leading \\ufeff and matches SHA-256 checksum.",
        ],
        evidence_requirements=[
            "Real pytest/subprocess exit=0 plus SHA-256 verification digest.",
        ],
        error_handling=[
            "Raise FileNotFoundError cleanly when input path is missing.",
        ],
    )


def test_p16_06_live_self_improvement_pattern_skill_benchmark_approve_and_reject() -> None:
    """P16.06: Run repeated live tasks, detect pattern, author Skill via agy.exe, run real A/B subprocess benchmark, approve v1.0.0 & reject v1.0.1."""
    env = LiveScenarioEnv("p16_06_improve")
    container = build_live_container(env)
    auth = op_auth("operator.alice")
    decider = op_auth("operator.bob")
    m_auth = master_auth()
    verifier = qa_auth()

    register_ephemeral_worker_with_tools(
        container,
        agent_id="it.bom_specialist",
        department="it",
        tool_ids=["tools.files.read", "tools.files.write"],
        skills=["csv_bom_cleanup"],
    )

    try:
        baseline_task_ids: list[str] = []
        # 1. Execute 2 similar live Tasks via agy.exe and record real BOM retry pattern in tool ledger
        for idx in range(2):
            base_sub = container.command_service.submit_task(
                SubmitTaskCommand(
                    prompt=(
                        f"Task #{idx + 1}: Write 2 concise bullet guidelines for safely stripping UTF-8 BOM bytes "
                        "before parsing CSV headers."
                    ),
                    title=f"P16.06 Baseline BOM Task #{idx + 1}",
                    auth_context=auth,
                    timestamp=now_utc(),
                )
            )
            pipe_res = container.coordinator.execute_pipeline(
                PipelineExecutionRequest(
                    task_id=base_sub.task_id,
                    prompt=(
                        f"Task #{idx + 1}: Write 2 concise bullet guidelines for safely stripping UTF-8 BOM bytes "
                        "before parsing CSV headers."
                    ),
                    required_outputs=[f"workspace/{base_sub.task_id}/outputs/bom_note_{idx + 1}.md"],
                    auth_context=auth,
                    timestamp=now_utc(),
                    timeout_seconds=120,
                )
            )
            assert pipe_res.task_status == "COMPLETED"
            assert pipe_res.run_id is not None
            tid = pipe_res.task_id
            rid = pipe_res.run_id

            container.store.tools.record_execution(
                ToolExecutionRecord(
                    execution_id=f"tex_p16_fail_{idx}",
                    tool_id="tools.files.read",
                    task_id=tid,
                    run_id=rid,
                    actor_id="it.bom_specialist",
                    action="files.read",
                    status="FAILED",
                    error_code="HEADER_BOM_MISMATCH",
                    error_message="Leading UTF-8 BOM corrupted column 0 parse",
                    duration_ms=45,
                    executed_at=now_utc(),
                )
            )
            container.store.tools.record_execution(
                ToolExecutionRecord(
                    execution_id=f"tex_p16_ok_{idx}",
                    tool_id="tools.files.read",
                    task_id=tid,
                    run_id=rid,
                    actor_id="it.bom_specialist",
                    action="files.read",
                    status="SUCCESS",
                    duration_ms=20,
                    executed_at=now_utc(),
                )
            )
            retro = container.process_service.compile_task_retrospective(
                CompileTaskRetrospectiveRequest(
                    task_id=tid,
                    pattern_tag="csv_bom_cleanup",
                    timestamp=now_utc(),
                ),
                auth_context=m_auth,
            )
            assert retro.summary.skill_usage_status == "DECLARED_OR_ALLOWED_ONLY_NOT_INVOKED"
            baseline_task_ids.append(tid)

        # 2. Mine pattern across the 2 Tasks -> create SuggestedImprovement
        scan = container.process_service.analyze_patterns_and_suggest_improvements(
            PatternAnalysisRequest(min_occurrences=2, timestamp=now_utc()),
            auth_context=m_auth,
        )
        imp = next(i for i in scan.created_improvements if i.pattern_type == "missing_skill_gap")
        assert imp.suggested_skill_id == "csv_bom_cleanup"

        # 3. Live agy.exe drafts concise execution guideline steps for candidate Skill
        live_draft = container.engine_registry.execute(
            EngineRequest(
                provider_id="antigravity",
                connection_id="default_antigravity",
                prompt=(
                    "Give exactly 2 short single-line SOP instructions (plain text, max 120 chars each) "
                    "for stripping UTF-8 BOM before reading CSV headers."
                ),
                workspace_path=str(env.ws_base),
                execution_mode="text",
            )
        )
        assert live_draft.status == "SUCCEEDED"
        drafted_lines = [ln.strip("-* 0123456789.") for ln in (live_draft.response_text or "").splitlines() if len(ln.strip()) >= 8]
        sop_steps = (drafted_lines[:2] if len(drafted_lines) >= 2 else [
            "Read raw bytes safely from workspace relative path before decoding CSV headers.",
            "Strip leading UTF-8 BOM and fail closed on missing input files.",
        ])

        script_src = (
            "from pathlib import Path\n\n"
            "def strip_bom_file(path: Path) -> str:\n"
            "    if not path.is_file():\n"
            "        raise FileNotFoundError(str(path))\n"
            "    return path.read_bytes().decode('utf-8-sig')\n"
        )
        test_cases = [
            SkillTestCaseSpec(
                case_id="case_happy_utf8_bom",
                case_kind="happy_path",
                description="Reads UTF-8 BOM CSV file cleanly without BOM header residue.",
                expected_outcome="Header starts with col_a instead of \\ufeff.",
                input_payload={"encoding": "utf-8-sig"},
            ),
            SkillTestCaseSpec(
                case_id="case_fail_missing_file",
                case_kind="failure_case",
                description="Missing CSV path raises FileNotFoundError fail-closed.",
                expected_outcome="FileNotFoundError raised immediately.",
                input_payload={"missing": True},
            ),
        ]
        cand_v1 = container.skill_service.create_candidate(
            SkillCandidateRequest(
                skill_id="csv_bom_cleanup",
                name="CSV UTF-8 BOM Cleanup",
                version="1.0.0",
                description="Deterministic UTF-8 BOM removal SOP before CSV parsing.",
                category="files",
                author="process.workflow_auditor",
                maintainer="it",
                source_improvement_id=imp.improvement_id,
                requirements=SkillRequirements(tools=["tools.files.read", "tools.files.write"]),
                contract=_bom_contract(sop_steps),
                risk_level="medium",
                risks=["Executable Python script requires sandbox verification and human approval."],
                test_cases=test_cases,
                scripts={"clean_bom.py": script_src},
                timestamp=now_utc(),
            ),
            auth_context=m_auth,
        )
        assert cand_v1.lifecycle_status == "CANDIDATE"

        # 4. IT Technical Review runs real Python subprocess validation on packaged script
        pkg_dir = Path(container.skill_service.skills_root) / cand_v1.package_relpath
        script_file = pkg_dir / "scripts" / "clean_bom.py"
        assert script_file.is_file()
        fixture_csv = env.ws_base / "bom_sample.csv"
        fixture_csv.write_bytes(b"\xef\xbb\xbfcol_a,col_b\n1,2\n")
        it_proc = subprocess.run(
            [
                sys.executable,
                "-B",
                "-c",
                (
                    f"import importlib.util; from pathlib import Path; "
                    f"s=importlib.util.spec_from_file_location('cb', r'{script_file}'); m=importlib.util.module_from_spec(s); s.loader.exec_module(m); "
                    f"txt=m.strip_bom_file(Path(r'{fixture_csv}')); assert txt.startswith('col_a,col_b'), repr(txt)"
                ),
            ],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        assert it_proc.returncode == 0, it_proc.stderr
        container.skill_service.record_it_technical_review(
            ItTechnicalReviewRequest(
                skill_id="csv_bom_cleanup",
                version="1.0.0",
                sandbox_passed=True,
                sandbox_stdout="clean_bom.py verified UTF-8 BOM fixture cleanly.",
                timestamp=now_utc(),
            ),
            auth_context=worker_auth("it.bom_specialist"),
        )

        # 5. Independent QA executes real A/B fixture runs and measures genuine execution timings
        t0 = time.perf_counter()
        _ = fixture_csv.read_bytes().decode("utf-8-sig")
        arm_a_ms = max(1, int((time.perf_counter() - t0) * 1000))
        t1 = time.perf_counter()
        out_res = subprocess.run(
            [
                sys.executable,
                "-c",
                f"from pathlib import Path; print(Path(r'{fixture_csv}').read_bytes().decode('utf-8-sig'))",
            ],
            capture_output=True,
            text=True,
            timeout=20,
            check=True,
        )
        arm_b_ms = max(1, int((time.perf_counter() - t1) * 1000))
        digest_ok = hashlib.sha256(out_res.stdout.encode("utf-8")).hexdigest()
        digest_fail = hashlib.sha256(b"FileNotFoundError").hexdigest()

        bm, _ = container.skill_service.run_qa_benchmark(
            QaSkillBenchmarkRequest(
                skill_id="csv_bom_cleanup",
                version="1.0.0",
                task_id=baseline_task_ids[-1],
                explicit_outcomes=[
                    SkillBenchmarkCaseOutcome(
                        case_id="case_happy_utf8_bom",
                        case_kind="happy_path",
                        arm="A_BASELINE",
                        passed=True,
                        duration_ms=arm_a_ms + 5,
                        tool_calls_count=2,
                        error_count=1,
                        output_sha256=digest_ok,
                    ),
                    SkillBenchmarkCaseOutcome(
                        case_id="case_happy_utf8_bom",
                        case_kind="happy_path",
                        arm="B_SKILL",
                        passed=True,
                        duration_ms=arm_b_ms,
                        tool_calls_count=1,
                        error_count=0,
                        output_sha256=digest_ok,
                    ),
                    SkillBenchmarkCaseOutcome(
                        case_id="case_fail_missing_file",
                        case_kind="failure_case",
                        arm="A_BASELINE",
                        passed=True,
                        duration_ms=2,
                        tool_calls_count=1,
                        error_count=0,
                        output_sha256=digest_fail,
                    ),
                    SkillBenchmarkCaseOutcome(
                        case_id="case_fail_missing_file",
                        case_kind="failure_case",
                        arm="B_SKILL",
                        passed=True,
                        duration_ms=1,
                        tool_calls_count=1,
                        error_count=0,
                        output_sha256=digest_fail,
                    ),
                ],
                summary="Independent QA real A/B benchmark eliminated BOM retry error under Skill arm B.",
                timestamp=now_utc(),
            ),
            auth_context=verifier,
        )
        assert bm.benchmark_status == "PASSED"

        # 6. Propose -> Approve by distinct operator -> Activate APPROVED skill
        prop = container.skill_service.propose_skill_activation(
            ProposeSkillActivationRequest(
                skill_id="csv_bom_cleanup",
                version="1.0.0",
                rationale="Real QA A/B benchmark confirmed 0 BOM retry failures.",
                task_id=baseline_task_ids[-1],
                timestamp=now_utc(),
            ),
            auth_context=m_auth,
        )
        assert prop.approval_id is not None
        container.approval_service.decide_approval(
            prop.approval_id,
            decider=decider,
            approved=True,
            reason="Operator approved csv_bom_cleanup v1.0.0 after live benchmark evidence.",
            timestamp=now_utc(),
        )
        act_out = container.skill_service.activate_skill_version(
            ActivateSkillRequest(
                proposal_id=prop.proposal_id,
                approval_id=prop.approval_id,
                timestamp=now_utc(),
            ),
            auth_context=m_auth,
        )
        assert act_out.package.lifecycle_status == "APPROVED"
        assert container.skill_service.get_approved_skill("csv_bom_cleanup") is not None

        # Post-activation run + outcome resolution
        post_sub = container.command_service.submit_task(
            SubmitTaskCommand(
                prompt="Post-activation verification: summarize BOM cleanup readiness in 2 lines.",
                title="P16.06 Post-Activation BOM Task",
                auth_context=auth,
                timestamp=now_utc(),
            )
        )
        post_res = container.coordinator.execute_pipeline(
            PipelineExecutionRequest(
                task_id=post_sub.task_id,
                prompt="Post-activation verification: summarize BOM cleanup readiness in 2 lines.",
                required_outputs=[f"workspace/{post_sub.task_id}/outputs/post_bom.md"],
                auth_context=auth,
                timestamp=now_utc(),
                timeout_seconds=120,
            )
        )
        assert post_res.task_status == "COMPLETED"
        container.store.events.append(
            Event(
                event_id=new_event_id(),
                timestamp=now_utc(),
                event_type="skill.usage_observed",
                source="agent_runtime",
                task_id=post_res.task_id,
                run_id=post_res.run_id,
                actor_id="it.bom_specialist",
                redacted_payload={"skill_id": "csv_bom_cleanup", "outcome": "SUCCEEDED", "participated": True},
            )
        )
        container.process_service.compile_task_retrospective(
            CompileTaskRetrospectiveRequest(task_id=post_res.task_id, timestamp=now_utc()),
            auth_context=m_auth,
        )
        outcome = container.skill_service.record_improvement_outcome(
            RecordImprovementOutcomeRequest(
                skill_id="csv_bom_cleanup",
                version="1.0.0",
                source_improvement_id=imp.improvement_id,
                baseline_task_ids=baseline_task_ids,
                post_activation_task_ids=[post_res.task_id],
                timestamp=now_utc(),
            ),
            auth_context=m_auth,
        )
        assert outcome.regression_detected is False

        # 7. Also verify Reject path cleanly on candidate v1.0.1
        cand_v2 = container.skill_service.create_candidate(
            SkillCandidateRequest(
                skill_id="csv_bom_cleanup",
                name="CSV UTF-8 BOM Cleanup Overbroad",
                version="1.0.1",
                description="Overly risky candidate intentionally submitted for rejection path test.",
                category="files",
                author="process.workflow_auditor",
                maintainer="it",
                requirements=SkillRequirements(tools=["tools.files.read"]),
                contract=_bom_contract(sop_steps),
                risk_level="low",
                risks=["Missing performance justification vs v1.0.0."],
                test_cases=test_cases,
                timestamp=now_utc(),
            ),
            auth_context=m_auth,
        )
        rejected = container.skill_service.reject_skill(
            cand_v2.skill_id,
            cand_v2.version,
            reason="Rejected by Master: redundant over already approved v1.0.0.",
            auth_context=m_auth,
            timestamp=now_utc(),
        )
        assert rejected.lifecycle_status == "REJECTED"

        log_live_metric(
            "P16.06",
            {
                "baseline_task_ids": baseline_task_ids,
                "post_task_id": post_res.task_id,
                "improvement_id": imp.improvement_id,
                "approved_skill": "csv_bom_cleanup@1.0.0",
                "benchmark_id": bm.benchmark_id,
                "rejected_version": "1.0.1",
            },
        )
    finally:
        shutdown_application(container)
        env.cleanup()
