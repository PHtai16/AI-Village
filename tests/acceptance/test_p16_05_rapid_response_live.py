"""Phase 16 / P16.05 Live Business Acceptance: Mid-Run Reception Triage, Narrow Routing & Master Decision."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import threading
import time

import pytest

from api.bootstrap import shutdown_application
from core.departments.reception_models import (
    IncomingSignalRequest,
    MasterIntakeAckRequest,
    UserRequestIntake,
)
from core.runtime import (
    GetTaskQuery,
    PipelineExecutionRequest,
    SubmitTaskCommand,
)
from tests.acceptance._live_env import (
    LiveScenarioEnv,
    build_live_container,
    log_live_metric,
    master_auth,
    now_utc,
    op_auth,
    require_live_mark,
)

pytestmark = require_live_mark


def test_p16_05_live_rapid_response_midrun_refinement_reception_and_master() -> None:
    """P16.05: Submit mid-run refinement + anomaly while live agy.exe executes; verify targeted Reception + Master ack."""
    env = LiveScenarioEnv("p16_05_rapid")
    container = build_live_container(env)
    auth = op_auth()
    m_auth = master_auth()

    try:
        sub = container.command_service.submit_task(
            SubmitTaskCommand(
                prompt="Generate live deployment verification notes cleanly in Markdown",
                title="P16.05 Rapid Response Live Task",
                auth_context=auth,
                timestamp=now_utc(),
            )
        )
        task_id = sub.task_id
        conv_id = sub.conversation_id
        out_rel = f"workspace/{task_id}/outputs/deploy_notes.md"

        live_started = threading.Event()
        orig_exec = container.engine_registry.execute

        def _spy_exec(*args: object, **kwargs: object):  # type: ignore[no-untyped-def]
            req_obj = args[0] if args else kwargs.get("request")
            prompt_txt = getattr(req_obj, "prompt", "") or ""
            if "preflight probe" not in prompt_txt:
                live_started.set()
            return orig_exec(*args, **kwargs)

        container.engine_registry.execute = _spy_exec  # type: ignore[method-assign]

        with ThreadPoolExecutor(max_workers=1) as pool:
            fut = pool.submit(
                container.coordinator.execute_pipeline,
                PipelineExecutionRequest(
                    task_id=task_id,
                    conversation_id=conv_id,
                    prompt=(
                        "Write a short deployment verification summary in Vietnamese explaining health checks, "
                        "SQLite WAL durability, and rollback readiness."
                    ),
                    required_outputs=[out_rel],
                    auth_context=auth,
                    timestamp=now_utc(),
                    timeout_seconds=120,
                ),
            )
            assert live_started.wait(timeout=30.0), "Live Task A did not enter Engine execution."

            # Wait briefly so Task status is committed RUNNING in SQLite
            deadline = time.monotonic() + 10.0
            cur_status = ""
            while time.monotonic() < deadline:
                cur_status = container.store.tasks.get_task(task_id).status
                if cur_status == "RUNNING":
                    break
                time.sleep(0.05)
            assert cur_status == "RUNNING"

            # 1. Mid-run user addendum through Reception (must NOT overwrite Task A or cancel live run)
            ref_outcome = container.reception_service.receive_user_request(
                UserRequestIntake(
                    conversation_id=conv_id,
                    source_channel="user",
                    title="Mid-flight addendum",
                    summary="Append SHA-256 verification checksum section to deliverable footer.",
                    intent_mode="REFINEMENT",
                    target_task_id=task_id,
                    active_task_squad=["it.artifact_worker"],
                    timestamp=now_utc(),
                ),
                auth_context=auth,
            )
            assert ref_outcome.classification == "APPENDED"
            assert ref_outcome.decision == "APPENDED_REFINEMENT"
            assert "it.artifact_worker" in ref_outcome.route_targets
            assert ref_outcome.task_refinement is not None

            # 2. Targeted anomaly signal (must route strictly to qa, resources, core.master without broadcast)
            sig_outcome = container.reception_service.triage_incoming_signal(
                IncomingSignalRequest(
                    source_channel="telemetry",
                    task_id=task_id,
                    is_anomaly=True,
                    summary="Provider latency spike observed mid-flight; notify relevant triage owners only.",
                    dedup_key=f"latency:{task_id}",
                    timestamp=now_utc(),
                ),
                auth_context=auth,
            )
            assert sig_outcome.classification == "ANOMALOUS"
            assert sig_outcome.escalated_to_master is True
            assert set(sig_outcome.route_targets).issuperset({"qa", "resources", "core.master"})
            assert "marketing" not in sig_outcome.route_targets

            # 3. Concurrent independent request while Task A runs -> QUEUED + PENDING_MASTER_REVIEW -> Master acknowledges
            queued_outcome = container.reception_service.receive_user_request(
                UserRequestIntake(
                    source_channel="user",
                    title="Concurrent rollback audit request",
                    summary="Audit post-deployment SQLite rollback checkpoints independently from ongoing deploy notes.",
                    intent_mode="AUTO",
                    timestamp=now_utc(),
                ),
                auth_context=auth,
            )
            assert queued_outcome.classification == "QUEUED"
            assert queued_outcome.master_handoff_status == "PENDING_MASTER_REVIEW"
            assert queued_outcome.related_task_id is not None and queued_outcome.related_task_id != task_id

            acked = container.reception_service.acknowledge_intake_by_master(
                MasterIntakeAckRequest(
                    intake_id=queued_outcome.intake_id,
                    expected_record_version=queued_outcome.record_version,
                    decision_note="Master acknowledged addendum on Task A and queued concurrent rollback audit independently.",
                    timestamp=now_utc(),
                ),
                auth_context=m_auth,
            )
            assert acked.master_handoff_status == "ACKNOWLEDGED_BY_MASTER"

            pipe_res = fut.result(timeout=120.0)

        assert pipe_res.task_status == "COMPLETED"
        assert pipe_res.qa_status == "VERIFIED_PASS"
        detail = container.read_service.get_task(GetTaskQuery(task_id=task_id, auth_context=auth))
        assert detail.status == "COMPLETED"

        refinements = container.reception_service.list_task_refinements(task_id, auth_context=auth)
        assert len(refinements) == 1
        assert refinements[0].refinement_id == ref_outcome.task_refinement.refinement_id

        journal_types_task_a = [e.event.event_type for e in container.store.events.read_entries(task_id=task_id, limit=200)]
        assert "reception.task_refined" in journal_types_task_a
        journal_types_queued = [
            e.event.event_type
            for e in container.store.events.read_entries(task_id=queued_outcome.related_task_id, limit=200)
        ]
        assert "reception.master_decision_recorded" in journal_types_queued

        inbox = container.read_service.list_action_inbox(auth)
        assert isinstance(inbox, list)

        log_live_metric(
            "P16.05",
            {
                "task_id": task_id,
                "run_id": pipe_res.run_id,
                "total_tokens": pipe_res.telemetry.total_tokens if pipe_res.telemetry else None,
                "intake_id": ref_outcome.intake_id,
                "refinement_id": refinements[0].refinement_id,
                "refinement_routes": ref_outcome.route_targets,
                "anomaly_routes": sig_outcome.route_targets,
                "master_handoff_status": acked.master_handoff_status,
                "final_task_status": detail.status,
            },
        )
    finally:
        shutdown_application(container)
        env.cleanup()
