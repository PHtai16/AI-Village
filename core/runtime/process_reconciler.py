"""Phase 11.5 / 11.5-H Process Learning Handoff Reconciler (P1, preserves 0020 immutability)."""

from __future__ import annotations

from datetime import datetime
import logging
from typing import Literal, Protocol, runtime_checkable

from pydantic import BaseModel, ConfigDict, Field

from core.contracts.identifiers import ProcessHandoffId, RunId, TaskId, validate_aware_datetime
from core.departments.process import ProcessDepartmentService
from core.departments.process_models import CompileTaskRetrospectiveRequest
from core.governance.models import TrustedAuthContext
from core.optimization.cleanup_models import (
    ProcessHandoffReconciliationRecord,
    ProcessLearningHandoffRecord,
    ProcessReconciliationStatus,
)
from engines.antigravity.diagnostics import redact_secrets

logger = logging.getLogger(__name__)


@runtime_checkable
class ProcessHandoffReconcileStorePort(Protocol):
    """Repository port decoupling ``ProcessLearningReconciler`` from SQLite details."""

    def get_handoff_by_id(self, handoff_id: str) -> ProcessLearningHandoffRecord | None:
        """Fetch immutable handoff packet by handoff_id."""

    def list_pending_process_handoffs(self) -> list[ProcessLearningHandoffRecord]:
        """List PENDING_PROCESS_LINK handoffs without a reconciliation entry."""

    def get_handoff_reconciliation(
        self,
        handoff_id: str,
    ) -> ProcessHandoffReconciliationRecord | None:
        """Fetch reconciliation link by handoff_id."""

    def record_handoff_reconciliation(
        self,
        *,
        handoff_id: str,
        task_id: str,
        run_id: str | None,
        retrospective_id: str | None,
        status: ProcessReconciliationStatus,
        note: str | None,
        reconciled_at: datetime,
    ) -> ProcessHandoffReconciliationRecord:
        """Persist reconciliation record without mutating process_learning_handoffs."""


class ProcessReconciliationItem(BaseModel):
    """Result for reconciling one Process learning handoff."""

    model_config = ConfigDict(extra="forbid")

    handoff_id: ProcessHandoffId
    task_id: TaskId
    run_id: RunId | None = None
    status: Literal["RECONCILED", "ALREADY_RECONCILED", "FAILED"]
    retrospective_id: str | None = None
    deduplicated: bool = False
    note: str | None = None


class ProcessReconciliationReport(BaseModel):
    """Summary across one batch pass of ``ProcessLearningReconciler``."""

    model_config = ConfigDict(extra="forbid")

    processed_count: int = Field(ge=0)
    reconciled_count: int = Field(ge=0)
    already_reconciled_count: int = Field(ge=0)
    failed_count: int = Field(ge=0)
    items: list[ProcessReconciliationItem] = Field(default_factory=list)


class ProcessLearningReconciler:
    """Compiles idempotent TaskRetrospectives for PENDING_PROCESS_LINK handoffs."""

    def __init__(
        self,
        *,
        cleanup_store: ProcessHandoffReconcileStorePort,
        process_service: ProcessDepartmentService,
    ) -> None:
        """Bind reconciler to append-only cleanup/handoff reader and Process compiler."""
        self._store = cleanup_store
        self._process = process_service

    def reconcile_handoff(
        self,
        handoff_id: str,
        *,
        auth_context: TrustedAuthContext,
        timestamp: datetime,
    ) -> ProcessReconciliationItem:
        """Compile or reuse a TaskRetrospective for ``handoff_id`` without mutating 0020 row."""
        validate_aware_datetime(timestamp, "timestamp")
        existing = self._store.get_handoff_reconciliation(handoff_id)
        if existing is not None and existing.status == "RECONCILED":
            return ProcessReconciliationItem(
                handoff_id=existing.handoff_id,
                task_id=existing.task_id,
                run_id=existing.run_id,
                status="ALREADY_RECONCILED",
                retrospective_id=existing.retrospective_id,
                deduplicated=True,
                note=existing.note or "Handoff already reconciled previously.",
            )

        handoff = self._store.get_handoff_by_id(handoff_id)
        if handoff is None:
            raise ValueError(f"Process learning handoff '{handoff_id}' does not exist.")

        if handoff.handoff_status == "DELIVERED_TO_PROCESS" and handoff.retrospective_id is not None:
            rec = self._store.record_handoff_reconciliation(
                handoff_id=handoff.handoff_id,
                task_id=handoff.task_id,
                run_id=handoff.run_id,
                retrospective_id=handoff.retrospective_id,
                status="RECONCILED",
                note="Linked directly from already-delivered handoff.",
                reconciled_at=timestamp,
            )
            return ProcessReconciliationItem(
                handoff_id=handoff.handoff_id,
                task_id=handoff.task_id,
                run_id=handoff.run_id,
                status="ALREADY_RECONCILED",
                retrospective_id=rec.retrospective_id,
                deduplicated=True,
                note=rec.note,
            )

        try:
            outcome = self._process.compile_task_retrospective(
                CompileTaskRetrospectiveRequest(
                    task_id=handoff.task_id,
                    run_id=handoff.run_id,
                    timestamp=timestamp,
                ),
                auth_context=auth_context,
            )
            retro_id = outcome.stored.retrospective_id
            note = (
                f"Linked to retrospective '{retro_id}' (cleanup={handoff.cleanup_id}, "
                f"deduplicated={outcome.deduplicated})."
            )
            self._store.record_handoff_reconciliation(
                handoff_id=handoff.handoff_id,
                task_id=handoff.task_id,
                run_id=handoff.run_id,
                retrospective_id=retro_id,
                status="RECONCILED",
                note=note,
                reconciled_at=timestamp,
            )
            return ProcessReconciliationItem(
                handoff_id=handoff.handoff_id,
                task_id=handoff.task_id,
                run_id=handoff.run_id,
                status="RECONCILED",
                retrospective_id=retro_id,
                deduplicated=outcome.deduplicated,
                note=note,
            )
        except Exception as exc:
            safe_err = redact_secrets(str(exc))[:500]
            logger.warning(
                "ProcessLearningReconciler failed for handoff=%s task=%s: %s",
                handoff.handoff_id,
                handoff.task_id,
                safe_err,
            )
            self._store.record_handoff_reconciliation(
                handoff_id=handoff.handoff_id,
                task_id=handoff.task_id,
                run_id=handoff.run_id,
                retrospective_id=None,
                status="FAILED",
                note=safe_err,
                reconciled_at=timestamp,
            )
            return ProcessReconciliationItem(
                handoff_id=handoff.handoff_id,
                task_id=handoff.task_id,
                run_id=handoff.run_id,
                status="FAILED",
                retrospective_id=None,
                deduplicated=False,
                note=safe_err,
            )

    def reconcile_pending(
        self,
        *,
        auth_context: TrustedAuthContext,
        timestamp: datetime,
    ) -> ProcessReconciliationReport:
        """Reconcile all pending PENDING_PROCESS_LINK handoffs idempotently."""
        validate_aware_datetime(timestamp, "timestamp")
        pending = self._store.list_pending_process_handoffs()
        items: list[ProcessReconciliationItem] = []
        for handoff in pending:
            items.append(
                self.reconcile_handoff(
                    handoff.handoff_id,
                    auth_context=auth_context,
                    timestamp=timestamp,
                )
            )
        return ProcessReconciliationReport(
            processed_count=len(items),
            reconciled_count=sum(1 for i in items if i.status == "RECONCILED"),
            already_reconciled_count=sum(1 for i in items if i.status == "ALREADY_RECONCILED"),
            failed_count=sum(1 for i in items if i.status == "FAILED"),
            items=items,
        )
