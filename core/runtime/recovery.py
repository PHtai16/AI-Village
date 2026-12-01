"""Phase 11.5 / 11.5-F Idempotent Startup Recovery Across All 7 Persistence Targets."""

from __future__ import annotations

from datetime import datetime
import logging
from typing import Any, Protocol, runtime_checkable

from core.contracts.event import Event, sanitize_event_payload
from core.contracts.identifiers import new_event_id, validate_aware_datetime
from core.contracts.run import Run
from core.contracts.task import Task
from core.departments.interrupts import InterruptRoutingService
from core.events.journal import EventJournal
from core.governance.models import TrustedAuthContext
from core.optimization.cleanup import PostTaskCleanupService
from core.optimization.cleanup_models import PostTaskCleanupRequest, ProcessLearningHandoffRecord
from core.optimization.scheduler import ExecutionSchedulerService
from core.orchestration.worker_sessions import WorkerSessionLifecycleService
from core.runtime.container_contracts import StartupRecoveryReport
from core.tasks.lifecycle import WorkflowLifecycleController

logger = logging.getLogger(__name__)


@runtime_checkable
class StartupTaskRunPort(Protocol):
    """Read-only Task and Run query port for startup recovery."""

    def list_tasks(self, *, status: Any = None, project_id: str | None = None) -> list[Task]:
        """List persisted Tasks."""

    def list_runs_for_task(self, task_id: str) -> list[Run]:
        """List Runs belonging to Task."""


@runtime_checkable
class StartupResourceRecoveryPort(Protocol):
    """Port expiring orphaned ACTIVE budget reservations at startup."""

    def expire_orphan_reservations(self, *, now: datetime) -> list[Any]:
        """Expire orphaned budget reservations."""


@runtime_checkable
class StartupCleanupRecoveryPort(Protocol):
    """Port inspecting pending handoffs and uncleaned terminal Tasks."""

    def list_pending_process_handoffs(self) -> list[ProcessLearningHandoffRecord]:
        """List pending process handoffs."""

    def list_terminal_tasks_without_cleanup(self) -> list[tuple[str, str | None]]:
        """List terminal Tasks lacking post-task cleanup."""


class StartupRecoveryService:
    """Reconciles interrupted runtime state cleanly across restarts without fabricating outcomes."""

    def __init__(
        self,
        *,
        task_reader: Any,
        run_reader: Any,
        event_journal: EventJournal,
        lifecycle_controller: WorkflowLifecycleController,
        scheduler_service: ExecutionSchedulerService,
        worker_session_service: WorkerSessionLifecycleService,
        resource_recovery: StartupResourceRecoveryPort | None = None,
        cleanup_recovery: StartupCleanupRecoveryPort | None = None,
        cleanup_service: PostTaskCleanupService | None = None,
        interrupt_service: InterruptRoutingService | None = None,
        process_reconciler: Any | None = None,
    ) -> None:
        """Bind startup recovery to persistence ports and domain services."""
        self._tasks = task_reader
        self._runs = run_reader
        self._journal = event_journal
        self._lifecycle = lifecycle_controller
        self._scheduler = scheduler_service
        self._worker_sessions = worker_session_service
        self._resources = resource_recovery
        self._cleanup_port = cleanup_recovery
        self._cleanup_service = cleanup_service
        self._interrupts = interrupt_service
        self._process_reconciler = process_reconciler

    def recover_on_startup(
        self,
        *,
        auth_context: TrustedAuthContext,
        timestamp: datetime,
        schema_version: int,
        hydrated_connections_count: int = 0,
        run_incomplete_cleanups: bool = False,
        run_process_reconciler: bool = False,
    ) -> StartupRecoveryReport:
        """Execute all 7 crash/restart recovery passes idempotently and record audit Event."""
        validate_aware_datetime(timestamp, "timestamp")
        notes: list[str] = []

        # 1. Recover interrupted RUNNING Tasks & Runs via WorkflowLifecycleController + WorkerSession reconcile.
        recovered_task_ids: list[str] = []
        recovered_run_ids: list[str] = []
        stale_sessions_closed: list[str] = []

        running_tasks = self._tasks.list_tasks(status="RUNNING")
        all_tasks = self._tasks.list_tasks()
        candidate_task_ids = {t.task_id for t in running_tasks}
        for t in all_tasks:
            runs = self._runs.list_runs_for_task(t.task_id)
            if any(r.status == "RUNNING" for r in runs):
                candidate_task_ids.add(t.task_id)

        for tid in sorted(candidate_task_ids):
            recon = self._lifecycle.reconcile_interrupted_task(
                tid,
                timestamp=timestamp,
                actor_id="core.master",
            )
            if recon.reconciliation_required or recon.interrupted_run_ids:
                recovered_task_ids.append(tid)
                recovered_run_ids.extend(recon.interrupted_run_ids)

        # 2. Recover expired or orphaned Scheduler leases.
        expired_leases = self._scheduler.recover_expired_leases(
            now=timestamp,
            auth_context=auth_context,
        )
        expired_lease_ids = [lease.lease_id for lease in expired_leases]

        # 3. Reconcile stale ACTIVE / IDLE Worker sessions left from crashed processes.
        for t in all_tasks:
            stored_sessions = self._worker_sessions._worker_sessions.list_stored_sessions(task_id=t.task_id)
            active_or_idle = [
                s
                for s in stored_sessions
                if s.session.status in {"ACTIVE", "IDLE"}
            ]
            if active_or_idle:
                self._worker_sessions.reconcile_worker_sessions(
                    t.task_id,
                    timestamp=timestamp,
                )
                for s in active_or_idle:
                    if not self._worker_sessions._live_handles.get(s.session.session_id):
                        try:
                            self._worker_sessions.transition_session(
                                s.session.session_id,
                                target_status="FAILED",
                                actor_id="core.master",
                                actor_kind="core_runtime",
                                reason="Recovered stale active worker session after restart without live process handle.",
                                evidence_summary="startup_recovery_unobservable_session",
                                timestamp=timestamp,
                            )
                            stale_sessions_closed.append(s.session.session_id)
                        except Exception as exc:
                            notes.append(f"Session '{s.session.session_id}' transition note: {exc}")

        # 4. Expire orphaned ACTIVE resource budget reservations.
        released_reservation_ids: list[str] = []
        if self._resources is not None:
            expired_res = self._resources.expire_orphan_reservations(now=timestamp)
            released_reservation_ids = [str(getattr(r, "reservation_id", r)) for r in expired_res]

        # 5. Detect pending Process learning handoffs (and optionally run P1 reconciler).
        pending_handoff_ids: list[str] = []
        reconciled_handoff_ids: list[str] = []
        if self._cleanup_port is not None:
            pending_handoffs = self._cleanup_port.list_pending_process_handoffs()
            pending_handoff_ids = [h.handoff_id for h in pending_handoffs]
            if run_process_reconciler and self._process_reconciler is not None and pending_handoffs:
                rep = self._process_reconciler.reconcile_pending(
                    auth_context=auth_context,
                    timestamp=timestamp,
                )
                reconciled_handoff_ids = [
                    item.handoff_id for item in rep.items if item.status == "RECONCILED"
                ]

        # 6. Detect (and optionally execute) incomplete post-task cleanups on terminal Tasks.
        incomplete_cleanup_task_ids: list[str] = []
        if self._cleanup_port is not None:
            uncleaned = self._cleanup_port.list_terminal_tasks_without_cleanup()
            incomplete_cleanup_task_ids = [tid for tid, _ in uncleaned]
            if run_incomplete_cleanups and self._cleanup_service is not None:
                for tid, rid in uncleaned:
                    try:
                        self._cleanup_service.cleanup_and_handoff(
                            PostTaskCleanupRequest(
                                task_id=tid,
                                run_id=rid,
                                force_partial_on_failed_run=True,
                                deliver_to_process=False,
                                idempotency_key=f"startup-cleanup:{tid}:{rid or 'none'}",
                                note="Startup recovery post-terminal safe cleanup.",
                                timestamp=timestamp,
                            ),
                            auth_context=auth_context,
                        )
                    except Exception as exc:
                        notes.append(f"Startup cleanup note for task '{tid}': {exc}")

        # 7. Surface unresolved open interrupts remaining across restart.
        open_interrupt_ids: list[str] = []
        if self._interrupts is not None:
            open_incidents = self._interrupts.recover_open_interrupts()
            open_interrupt_ids = [inc.incident_id for inc in open_incidents]

        audit_ev = Event(
            event_id=new_event_id(),
            timestamp=timestamp,
            event_type="runtime.startup_recovery_recorded",
            source="core_runtime",
            actor_id="core.master",
            correlation_id=f"startup-{int(timestamp.timestamp())}",
            redacted_payload=sanitize_event_payload(
                {
                    "schema_version": schema_version,
                    "hydrated_connections_count": hydrated_connections_count,
                    "recovered_tasks_count": len(recovered_task_ids),
                    "expired_leases_count": len(expired_lease_ids),
                    "stale_sessions_closed_count": len(stale_sessions_closed),
                    "released_reservations_count": len(released_reservation_ids),
                    "pending_handoffs_count": len(pending_handoff_ids),
                    "incomplete_cleanups_count": len(incomplete_cleanup_task_ids),
                    "open_interrupts_count": len(open_interrupt_ids),
                }
            ),
        )
        self._journal.append(audit_ev)

        return StartupRecoveryReport(
            started_at=timestamp,
            schema_version=schema_version,
            hydrated_connections_count=hydrated_connections_count,
            recovered_task_ids=recovered_task_ids,
            recovered_run_ids=list(dict.fromkeys(recovered_run_ids)),
            expired_lease_ids=expired_lease_ids,
            stale_sessions_closed=stale_sessions_closed,
            released_reservation_ids=released_reservation_ids,
            pending_handoff_ids=pending_handoff_ids,
            reconciled_handoff_ids=reconciled_handoff_ids,
            incomplete_cleanup_task_ids=incomplete_cleanup_task_ids,
            open_interrupt_ids=open_interrupt_ids,
            audit_event_id=audit_ev.event_id,
            notes=notes,
        )
