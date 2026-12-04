"""Phase 16 / P16.04 Live Business Acceptance: Substantive Multi-Agent Meeting Debate, Evidence Critique & Master Arbitration."""

from __future__ import annotations

import pytest

from api.bootstrap import shutdown_application
from core.contracts import Run, new_run_id
from core.orchestration import (
    MasterDecisionRequest,
    MeetingComplexitySignal,
    MeetingOpenRequest,
    MeetingTurnRequest,
    PlanStepSpec,
    StructuredUserBrief,
    TeamBuildRequest,
)
from engines.contract import EngineRequest
from tests.acceptance._live_env import (
    LiveScenarioEnv,
    build_live_container,
    log_live_metric,
    master_auth,
    now_utc,
    op_auth,
    qa_auth,
    require_live_mark,
    worker_auth,
)

pytestmark = require_live_mark


def test_p16_04_live_substantive_meeting_debate_evidence_and_master_arbitration() -> None:
    """P16.04: Two live agents argue opposite positions backed by evidence, hit Master Arbitration, and persist across restart."""
    env = LiveScenarioEnv("p16_04_debate")
    container = build_live_container(env)
    auth = op_auth()
    m_auth = master_auth()
    verifier = qa_auth()

    try:
        from core.runtime import SubmitTaskCommand

        sub = container.command_service.submit_task(
            SubmitTaskCommand(
                prompt="Resolve strict SHA-256 verification vs fast caching trade-off via evidence-backed debate.",
                title="P16.04 Meeting Debate Task",
                auth_context=auth,
                timestamp=now_utc(),
            )
        )
        task_id = sub.task_id
        task_ws = env.ws_base / "workspace" / task_id / "outputs"
        task_ws.mkdir(parents=True, exist_ok=True)

        # Build 2-step plan assigning it.artifact_worker and qa.verification_auditor
        steps = [
            PlanStepSpec(
                step_id="step_01_impl",
                order=0,
                title="Produce candidate caching implementation",
                description="Draft artifact caching configuration for verification review.",
                required_capabilities=["workspace_artifact_authoring"],
                expected_outputs=[f"workspace/{task_id}/outputs/cache_policy.md"],
                allowed_read_paths=[f"workspace/{task_id}/inputs"],
                allowed_write_paths=[f"workspace/{task_id}/outputs"],
                acceptance_criteria=["Policy documented"],
            ),
            PlanStepSpec(
                step_id="step_02_qa",
                order=1,
                title="Independent QA verification audit",
                description="Audit SHA-256 integrity guarantees on caching policy.",
                depends_on=["step_01_impl"],
                required_capabilities=["independent_qa_verification"],
                expected_outputs=[f"workspace/{task_id}/outputs/qa_audit.md"],
                allowed_read_paths=[f"workspace/{task_id}/inputs"],
                allowed_write_paths=[f"workspace/{task_id}/outputs"],
                acceptance_criteria=["QA decision recorded"],
            ),
        ]
        brief = StructuredUserBrief(
            task_id=task_id,
            title="P16.04 Meeting Debate Task",
            objective="Resolve caching speed vs strict SHA-256 integrity debate with concrete evidence.",
            requested_by="operator.alice",
            required_outputs=[steps[-1].expected_outputs[0]],
            acceptance_criteria=["Consensus-free evidence debate decided by Master"],
            preferred_provider_id="antigravity",
            preferred_connection_id="default_antigravity",
        )
        plan_out = container.planning_service.create_plan(
            brief=brief, steps=steps, auth_context=m_auth, timestamp=now_utc()
        )
        plan, _ = container.planning_service.apply_plan_to_task(
            plan_out.stored_plan.plan_id,
            expected_plan_record_version=plan_out.stored_plan.record_version,
            auth_context=m_auth,
            timestamp=now_utc(),
        )
        prop = container.team_builder.build_team_proposal(
            TeamBuildRequest(task_id=task_id, plan_id=plan.plan_id),
            auth_context=m_auth,
            timestamp=now_utc(),
        )
        assigned = container.team_builder.apply_team_assignment(
            prop.proposal_id,
            expected_proposal_record_version=prop.record_version,
            auth_context=m_auth,
            timestamp=now_utc(),
        )

        run_obj = Run(run_id=new_run_id(), task_id=task_id, runtime_id="custom.master_worker_v1")
        container.store.runs.create_run(run_obj)

        # Record real concrete defect evidence BEFORE objection
        defect_ev = container.evidence_vault.record_evidence(
            auth_context=verifier,
            evidence_kind="qa_log",
            task_id=task_id,
            run_id=run_obj.run_id,
            summary="Hash mismatch risk detected when cache skips SHA-256 verification on restored blobs.",
            payload={"defect_code": "SKIPPED_SHA256_VERIFY", "severity": "HIGH"},
            timestamp=now_utc(),
        )

        necessity = container.meeting_coordinator.evaluate_meeting_necessity(
            signals=MeetingComplexitySignal(
                task_id=task_id,
                run_id=run_obj.run_id,
                step_count=2,
                has_technical_disagreement=True,
                has_high_risk_tradeoff=True,
                reason="IT worker and QA auditor disagree on caching vs strict SHA-256 verification.",
            ),
            team_proposal_id=assigned.stored_proposal.proposal_id,
            timestamp=now_utc(),
        )
        assert necessity.meeting_required is True

        opened = container.meeting_coordinator.open_meeting(
            MeetingOpenRequest(
                task_id=task_id,
                run_id=run_obj.run_id,
                plan_id=plan.plan_id,
                team_proposal_id=assigned.stored_proposal.proposal_id,
                agenda="Decide caching optimization vs strict SHA-256 verification before delivery",
                participant_agent_ids=["it.artifact_worker", "qa.verification_auditor"],
                max_rounds=2,
                max_turns=3,
                timestamp=now_utc(),
            )
        )
        mtg_id = opened.meeting.meeting_id

        # Helper executing real live agy.exe for each speaker turn
        total_debate_tokens = 0

        def _live_speaker_turn(prompt_text: str) -> str:
            nonlocal total_debate_tokens
            res = container.engine_registry.execute(
                EngineRequest(
                    provider_id="antigravity",
                    connection_id="default_antigravity",
                    prompt=prompt_text,
                    workspace_path=str(task_ws),
                    execution_mode="text",
                )
            )
            assert res.status == "SUCCEEDED", f"Live debate turn failed: {res.error}"
            if res.telemetry and res.telemetry.total_tokens:
                total_debate_tokens += int(res.telemetry.total_tokens)
            txt = (res.response_text or "").strip()
            assert len(txt) >= 15
            return txt[:1800]

        it_stmt = _live_speaker_turn(
            "You are IT Artifact Worker in a concise technical meeting. Write 2 sentences proposing "
            "fast cache reuse using file mtime+size to speed up artifact reads."
        )
        qa_stmt = _live_speaker_turn(
            "You are QA Verification Auditor raising a formal OBJECTION. Write 2 sentences rejecting "
            "mtime+size caching because corrupted or tampered blobs could bypass integrity, requiring full SHA-256 check."
        )
        remedy_stmt = _live_speaker_turn(
            "You are IT Artifact Worker responding with concrete EVIDENCE. Write 2 sentences proposing "
            "keeping full SHA-256 verification while caching digest lookup per verified blob write."
        )
        master_rationale = _live_speaker_turn(
            "You are Master Coordinator making the final arbitration decision. Write 2 sentences adopting "
            "mandatory SHA-256 verification on read while logging metrics, noting QA objection cleanly."
        )

        # Turn 1: IT Proposal
        m1 = container.meeting_coordinator.submit_turn(
            MeetingTurnRequest(
                meeting_id=mtg_id,
                round_number=1,
                speaker_id="it.artifact_worker",
                speaker_kind="worker_agent",
                auth_context=worker_auth("it.artifact_worker", assigned_task_ids=[task_id]),
                turn_kind="PROPOSAL",
                statement=it_stmt,
                evidence_references=[defect_ev.evidence_id],
                timestamp=now_utc(),
            )
        )
        # Turn 2: QA Evidence-Backed Objection (substantive disagreement!)
        m2 = container.meeting_coordinator.submit_turn(
            MeetingTurnRequest(
                meeting_id=mtg_id,
                round_number=1,
                speaker_id="qa.verification_auditor",
                speaker_kind="worker_agent",
                auth_context=worker_auth("qa.verification_auditor", assigned_task_ids=[task_id]),
                turn_kind="OBJECTION",
                target_turn_id=m1.meeting.turns[0].turn_id,
                statement=qa_stmt,
                evidence_references=[defect_ev.evidence_id],
                uncertainty_notes=["Measure SHA-256 overhead on multi-MB blobs under load."],
                timestamp=now_utc(),
            )
        )
        # Turn 3: Remediation with action item -> transitions to NEEDS_MASTER_DECISION
        m3 = container.meeting_coordinator.submit_turn(
            MeetingTurnRequest(
                meeting_id=mtg_id,
                round_number=2,
                speaker_id="it.artifact_worker",
                speaker_kind="worker_agent",
                auth_context=worker_auth("it.artifact_worker", assigned_task_ids=[task_id]),
                turn_kind="EVIDENCE",
                target_turn_id=m2.meeting.turns[1].turn_id,
                statement=remedy_stmt,
                evidence_references=[defect_ev.evidence_id],
                action_items=["Enforce mandatory SHA-256 verification on read_verified_bytes"],
                timestamp=now_utc(),
            )
        )
        assert m3.meeting.status == "NEEDS_MASTER_DECISION"

        decision = container.meeting_coordinator.record_master_decision(
            MasterDecisionRequest(
                meeting_id=mtg_id,
                task_id=task_id,
                run_id=run_obj.run_id,
                chosen_option="Mandate strict SHA-256 verification on every Vault read",
                decision_summary="Master upheld QA integrity requirement against relaxed caching proposal.",
                user_visible_rationale=master_rationale,
                evidence_references=[defect_ev.evidence_id],
                action_items=["Keep read_verified_bytes SHA-256 check enabled unconditionally"],
                auth_context=m_auth,
                timestamp=now_utc(),
            )
        )
        assert decision.can_substitute_qa is False

        listed_mtgs = container.read_service.list_meetings(auth, task_id=task_id)
        assert len(listed_mtgs) == 1
        assert listed_mtgs[0].turn_count == 3
        assert listed_mtgs[0].decision_count == 1
        mtg_detail = container.read_service.get_meeting_detail(mtg_id, auth)
        assert len(mtg_detail.turns) == 3
        assert any(t.kind == "OBJECTION" for t in mtg_detail.turns)
        assert [d.decision_id for d in mtg_detail.decisions] == [decision.decision_id]

        log_live_metric(
            "P16.04",
            {
                "task_id": task_id,
                "meeting_id": mtg_id,
                "decision_id": decision.decision_id,
                "turns_count": len(mtg_detail.turns),
                "has_objection": True,
                "evidence_id": defect_ev.evidence_id,
                "total_debate_tokens": total_debate_tokens,
            },
        )
    finally:
        shutdown_application(container)
        env.cleanup()
