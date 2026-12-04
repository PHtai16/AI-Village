"""Phase 15 / P15.01: Unit & Contract Tests (Event schemas, Checklist/Kanban, Task State, Role/Permission)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
import re

from pydantic import ValidationError
import pytest

from core.agents.loader import load_agent_manifest_file
from core.contracts import (
    ChecklistItem,
    Event,
    Run,
    Task,
    new_event_id,
    new_evidence_id,
    new_run_id,
    new_task_id,
    sanitize_event_payload,
)
from core.events import InMemoryEventJournal, replay_task_history
from core.governance import (
    ApprovalPolicyContext,
    ApprovalRequest,
    ApprovalService,
    PermissionManager,
    PolicyEvaluator,
    PolicyRequest,
    TrustedAuthContext,
    build_default_policy_rules,
)
from core.tasks import (
    TERMINAL_TASK_STATUSES,
    VALID_TASK_STATUSES,
    QaVerificationEvidence,
    TaskTransitionRequest,
    TransitionContext,
    transition_task,
)
from core.tasks.projections import KANBAN_COLUMN_ORDER, KANBAN_STATUS_MAP, project_checklist, project_kanban_board

REPO_ROOT = Path(__file__).resolve().parents[2]
UI_TASK_DASHBOARD = REPO_ROOT / "ui" / "src" / "dashboard" / "TaskDashboardView.jsx"


def _utc(minute: int = 0) -> datetime:
    return datetime(2026, 12, 4, 10, minute, 0, tzinfo=timezone.utc)


def test_p15_01_event_schema_strict_replay_and_secret_redaction() -> None:
    """Events reject unknown fields, enforce monotonic sequence replay, and redact secrets."""
    with pytest.raises(ValidationError):
        Event(
            event_id=new_event_id(),
            timestamp=_utc(0),
            event_type="task.created",
            source="core_runtime",
            correlation_id="corr-strict-1",
            unexpected_extra_field="forbidden",  # type: ignore[call-arg]
        )

    fake_key = "sk-" + "UnitContractSecretKey1234567890"
    with pytest.raises(ValidationError):
        Event(
            event_id=new_event_id(),
            timestamp=_utc(1),
            event_type="task.created",
            source="core_runtime",
            correlation_id="corr-secret-1",
            redacted_payload={"raw": fake_key},
        )

    scrubbed = sanitize_event_payload({"note": f"Attempted {fake_key}"})
    assert fake_key not in str(scrubbed)

    journal = InMemoryEventJournal()
    tid = new_task_id()
    ev1 = Event(
        event_id=new_event_id(),
        timestamp=_utc(2),
        event_type="task.created",
        source="core_runtime",
        task_id=tid,
        correlation_id="corr-replay-1",
        redacted_payload={"initial_status": "QUEUED", "note": scrubbed["note"]},
    )
    ev2 = Event(
        event_id=new_event_id(),
        timestamp=_utc(3),
        event_type="task.status_changed",
        source="orchestrator",
        actor_id="core.master",
        task_id=tid,
        correlation_id="corr-replay-1",
        redacted_payload={"previous_status": "QUEUED", "new_status": "ASSIGNED"},
    )
    r1 = journal.append(ev1)
    r2 = journal.append(ev2)
    assert r1.entry.sequence_number < r2.entry.sequence_number

    entries = journal.read_entries(task_id=tid)
    baseline = Task(
        task_id=tid,
        title="Baseline task",
        description="Replay contract check",
        requested_by="operator.alice",
        status="QUEUED",
        created_at=_utc(1),
        updated_at=_utc(1),
    )
    replay = replay_task_history(entries, task_id=tid, baseline_task=baseline)
    assert replay.status == "VALID"
    assert replay.replayed_status == "ASSIGNED"


def test_p15_01_checklist_kanban_mapping_covers_all_task_statuses() -> None:
    """Backend Kanban projection & 2D TaskDashboardView cover every non-NEW TaskStatus without fake %."""
    active_statuses = VALID_TASK_STATUSES - {"NEW"}
    assert active_statuses.issubset(set(KANBAN_STATUS_MAP.keys()))

    # Verify UI TaskDashboardView KANBAN_COLUMNS covers every active TaskStatus
    ui_text = UI_TASK_DASHBOARD.read_text(encoding="utf-8")
    for status in sorted(active_statuses):
        assert re.search(rf"['\"]{status}['\"]", ui_text), f"Status '{status}' missing from UI Kanban columns"

    t0 = _utc(0)
    tasks = [
        Task(
            task_id=new_task_id(),
            title=f"Task {st}",
            description="Contract mapping check",
            requested_by="operator.alice",
            status=st,  # type: ignore[arg-type]
            created_at=t0,
            updated_at=t0,
        )
        for st in sorted(active_statuses)
    ]
    board = project_kanban_board(tasks)
    assert board.total_tasks == len(active_statuses)
    assert [col.column_id for col in board.columns] == list(KANBAN_COLUMN_ORDER)
    assert sum(col.task_count for col in board.columns) == len(active_statuses)

    sample_tid = tasks[0].task_id
    items = [
        ChecklistItem(
            task_id=sample_tid,
            order=i,
            title=f"Step {i}",
            status="COMPLETED" if i == 0 else "IN_PROGRESS",
            evidence_reference="ev_verified_0" if i == 0 else None,
            completed_at=_utc(5) if i == 0 else None,
        )
        for i in range(3)
    ]
    chk_proj = project_checklist(sample_tid, items)
    assert chk_proj.verified_completed_items == 1
    assert chk_proj.total_items == 3
    assert chk_proj.ratio_display == "1/3"
    assert "percent" not in chk_proj.model_dump()


def test_p15_01_task_state_machine_fail_closed_invariants() -> None:
    """Terminal tasks never reopen and COMPLETED rejects self-attestation without QA evidence."""
    t0 = _utc(0)
    task = Task(
        task_id=new_task_id(),
        title="Fail-closed invariant test",
        description="Verify transition guards",
        requested_by="operator.alice",
        status="RUNNING",
        assigned_agent_ids=["it.artifact_worker"],
        created_at=t0,
        updated_at=t0,
    )

    # Attempt self-attested completion by worker -> MUST FAIL
    bad_ctx = TransitionContext(
        actor_id="it.artifact_worker",
        actor_kind="worker_agent",
        timestamp=_utc(2),
        reason="Worker tries to mark own work completed",
        qa_evidence=QaVerificationEvidence(
            verifier_source="independent_qa",
            verifier_actor_id="it.artifact_worker",
            verification_status="VERIFIED_PASS",
            verified_at=_utc(2),
            summary="Self-pass attempt",
        ),
    )
    res_bad = transition_task(
        TaskTransitionRequest(task=task, target_status="COMPLETED", context=bad_ctx),
    )
    assert res_bad.accepted is False

    # Independent QA completion -> ALLOWED
    good_ctx = TransitionContext(
        actor_id="qa.verification_auditor",
        actor_kind="qa_verifier",
        timestamp=_utc(3),
        reason="Independent QA verified deliverable",
        qa_evidence=QaVerificationEvidence(
            verifier_source="independent_qa",
            verifier_actor_id="qa.verification_auditor",
            verification_status="VERIFIED_PASS",
            verified_at=_utc(3),
            summary="Independent SHA-256 & output check passed",
        ),
    )
    res_ok = transition_task(
        TaskTransitionRequest(task=task, target_status="COMPLETED", context=good_ctx),
    )
    assert res_ok.accepted is True
    assert res_ok.task is not None and res_ok.task.status == "COMPLETED"

    # Attempting to reopen terminal states -> MUST FAIL
    for terminal_status in sorted(TERMINAL_TASK_STATUSES):
        terminal_task = task.model_copy(update={"status": terminal_status, "finished_at": _utc(4)})
        reopen = transition_task(
            TaskTransitionRequest(
                task=terminal_task,
                target_status="RUNNING",
                context=TransitionContext(
                    actor_id="operator.alice",
                    actor_kind="operator",
                    timestamp=_utc(5),
                    reason="Illegal reopen attempt",
                ),
            ),
        )
        assert reopen.accepted is False
        assert reopen.error is not None


def test_p15_01_roles_and_permissions_fail_closed() -> None:
    """All 10 static manifests declare zero raw tools, and PermissionManager/ApprovalService deny escalation."""
    agents_dir = REPO_ROOT / "agents"
    manifests = [load_agent_manifest_file(p, allowed_root=agents_dir) for p in sorted(agents_dir.rglob("agent.yaml"))]
    assert len(manifests) == 10
    for m in manifests:
        assert m.tools.allowed == []
        assert m.skills.allowed == []

    journal = InMemoryEventJournal()

    class _InMemoryApprovalRepo:
        def __init__(self) -> None:
            self.items: dict[str, ApprovalRequest] = {}

        def create_approval(self, approval: ApprovalRequest) -> ApprovalRequest:
            self.items[approval.approval_id] = approval
            return approval

        def get_approval(self, approval_id: str) -> ApprovalRequest | None:
            return self.items.get(approval_id)

        def update_decision(self, approval: ApprovalRequest, *, expected_version: int) -> ApprovalRequest:
            cur = self.items[approval.approval_id]
            assert cur.version == expected_version
            updated = approval.model_copy(update={"version": expected_version + 1})
            self.items[approval.approval_id] = updated
            return updated

        def consume_and_execute(self, *, approval_id, expected_version, consumed_at, consumed_event, action_fn):
            cur = self.items[approval_id]
            journal.append(consumed_event)
            out = cur.model_copy(update={"status": "CONSUMED", "version": expected_version + 1})
            self.items[approval_id] = out
            return out, action_fn()

    approval_svc = ApprovalService(_InMemoryApprovalRepo(), journal)
    pm = PermissionManager(
        evaluator=PolicyEvaluator(rules=build_default_policy_rules()),
        journal=journal,
        approval_service=approval_svc,
    )

    worker = TrustedAuthContext(
        actor_id="it.artifact_worker",
        actor_kind="worker_agent",
        auth_source="application_boundary",
        authenticated=True,
        allowed_actions=["task.read", "approval.request"],
        allowed_tools=[],
    )
    op = TrustedAuthContext(
        actor_id="operator.alice",
        actor_kind="human_operator",
        auth_source="operator_session",
        authenticated=True,
        allowed_actions=["*"],
        allowed_tools=["*"],
    )

    # Worker cannot manage BYOK connections or purge trash directly
    assert (
        pm.evaluate_and_audit(
            PolicyRequest(
                auth_context=worker,
                action="connection.manage",
                resource="provider:google_gemini",
                timestamp=_utc(1),
                correlation_id="corr-perm-1",
            )
        ).decision
        == "DENY"
    )
    assert (
        pm.evaluate_and_audit(
            PolicyRequest(
                auth_context=worker,
                action="trash.purge",
                resource="vault:artifact:art_123",
                timestamp=_utc(2),
                correlation_id="corr-perm-2",
            )
        ).decision
        in {"DENY", "REQUIRE_APPROVAL"}
    )

    # Worker cannot self-approve own ApprovalRequest
    apr = approval_svc.create_approval_request(
        requester=worker,
        action="files.delete",
        target_resource="task:t_1",
        task_id=None,
        run_id=None,
        request_fingerprint="a" * 64,
        policy_snapshot=ApprovalPolicyContext(
            matched_rule_ids=["gov.require_approval_sensitive_admin_ops"],
            rule_versions={"gov.require_approval_sensitive_admin_ops": "1.0.0"},
            reason_code="REQUIRE_APPROVAL",
        ),
        risk_summary="Self-approval boundary test",
        requested_at=_utc(3),
        expires_at=_utc(3) + timedelta(minutes=10),
    )
    with pytest.raises(Exception):
        approval_svc.decide_approval(
            apr.approval_id,
            decider=worker,
            approved=True,
            reason="Self-approval must fail",
            timestamp=_utc(4),
        )

    # Distinct operator can decide cleanly
    decided = approval_svc.decide_approval(
        apr.approval_id,
        decider=op,
        approved=False,
        reason="Operator rejected test request",
        timestamp=_utc(5),
    )
    assert decided.status == "REJECTED"
