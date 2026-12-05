"""SQLite persistence for Versioned Flow Library and 2-Ledger Learning."""

from __future__ import annotations

from datetime import datetime
import json
import sqlite3
from typing import Any

from core.runtime.flow_library import (
    FlowLibraryRepository,
    FlowStepSpec,
    FlowVersionStatus,
    LearningLedgerEntry,
    LedgerKind,
    WorkflowDetailDTO,
    WorkflowSummaryDTO,
    WorkflowTemplateRecord,
    WorkflowVersionRecord,
)


def _row_to_flow(row: sqlite3.Row) -> WorkflowTemplateRecord:
    return WorkflowTemplateRecord(
        flow_id=row["flow_id"],
        name=row["name"],
        description=row["description"],
        active_version_id=row["active_version_id"],
        source_task_id=row["source_task_id"],
        created_by=row["created_by"],
        created_at=datetime.fromisoformat(row["created_at"]),
        updated_at=datetime.fromisoformat(row["updated_at"]),
    )


def _row_to_version(row: sqlite3.Row) -> WorkflowVersionRecord:
    raw_steps = json.loads(row["steps_json"] or "[]")
    raw_metrics = json.loads(row["metrics_json"] or "{}")
    return WorkflowVersionRecord(
        version_id=row["version_id"],
        flow_id=row["flow_id"],
        version=row["version"],
        status=row["status"],
        parent_version_id=row["parent_version_id"],
        steps=[FlowStepSpec.model_validate(item) for item in raw_steps],
        changelog=row["changelog"],
        metrics=raw_metrics if isinstance(raw_metrics, dict) else {},
        risk_level=row["risk_level"],
        created_by=row["created_by"],
        created_at=datetime.fromisoformat(row["created_at"]),
    )


def _row_to_ledger(row: sqlite3.Row) -> LearningLedgerEntry:
    raw_payload = json.loads(row["payload_json"] or "{}")
    return LearningLedgerEntry(
        entry_id=row["entry_id"],
        ledger_kind=row["ledger_kind"],
        task_id=row["task_id"],
        flow_id=row["flow_id"],
        step_id=row["step_id"],
        role_or_skill=row["role_or_skill"],
        error_tag=row["error_tag"],
        payload=raw_payload if isinstance(raw_payload, dict) else {},
        promoted_rule_text=row["promoted_rule_text"],
        created_by=row["created_by"],
        created_at=datetime.fromisoformat(row["created_at"]),
    )


class SQLiteFlowLibraryRepository(FlowLibraryRepository):
    """Durable SQLite repository for versioned workflows and learning ledgers."""

    def __init__(self, store: Any) -> None:
        self._store = store

    def insert_flow_with_version(
        self,
        flow: WorkflowTemplateRecord,
        version: WorkflowVersionRecord,
    ) -> WorkflowTemplateRecord:
        steps_json = json.dumps([s.model_dump(mode="json") for s in version.steps], ensure_ascii=False)
        metrics_json = json.dumps(version.metrics, ensure_ascii=False)
        with self._store.transaction_scope() as conn:
            conn.execute(
                """
                INSERT INTO workflow_templates (
                    flow_id, name, description, active_version_id, source_task_id,
                    created_by, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    flow.flow_id,
                    flow.name,
                    flow.description,
                    flow.active_version_id,
                    flow.source_task_id,
                    flow.created_by,
                    flow.created_at.isoformat(),
                    flow.updated_at.isoformat(),
                ),
            )
            conn.execute(
                """
                INSERT INTO workflow_versions (
                    version_id, flow_id, version, status, parent_version_id,
                    steps_json, changelog, metrics_json, risk_level, created_by, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    version.version_id,
                    version.flow_id,
                    version.version,
                    version.status,
                    version.parent_version_id,
                    steps_json,
                    version.changelog,
                    metrics_json,
                    version.risk_level,
                    version.created_by,
                    version.created_at.isoformat(),
                ),
            )
        return flow

    def list_flows(self, *, query: str | None = None) -> list[WorkflowSummaryDTO]:
        q = (query or "").strip().lower()
        with self._store.open_connection() as conn:
            flow_rows = conn.execute(
                "SELECT * FROM workflow_templates ORDER BY updated_at DESC, created_at DESC;"
            ).fetchall()
            out: list[WorkflowSummaryDTO] = []
            for frow in flow_rows:
                flow = _row_to_flow(frow)
                if q and q not in flow.name.lower() and q not in flow.description.lower():
                    continue
                ver_rows = conn.execute(
                    "SELECT * FROM workflow_versions WHERE flow_id = ? ORDER BY created_at DESC;",
                    (flow.flow_id,),
                ).fetchall()
                versions = [_row_to_version(vr) for vr in ver_rows]
                active_ver = next(
                    (v for v in versions if v.version_id == flow.active_version_id),
                    next((v for v in versions if v.status == "ACTIVE"), versions[0] if versions else None),
                )
                out.append(
                    WorkflowSummaryDTO(
                        flow=flow,
                        active_version=active_ver,
                        version_count=len(versions),
                    )
                )
            return out

    def get_flow_detail(self, flow_id: str) -> WorkflowDetailDTO | None:
        with self._store.open_connection() as conn:
            frow = conn.execute(
                "SELECT * FROM workflow_templates WHERE flow_id = ?;",
                (flow_id,),
            ).fetchone()
            if frow is None:
                return None
            flow = _row_to_flow(frow)
            ver_rows = conn.execute(
                "SELECT * FROM workflow_versions WHERE flow_id = ? ORDER BY created_at DESC;",
                (flow_id,),
            ).fetchall()
            versions = [_row_to_version(vr) for vr in ver_rows]
            active_ver = next(
                (v for v in versions if v.version_id == flow.active_version_id),
                next((v for v in versions if v.status == "ACTIVE"), None),
            )
            return WorkflowDetailDTO(flow=flow, active_version=active_ver, versions=versions)

    def insert_version(self, version: WorkflowVersionRecord) -> WorkflowVersionRecord:
        steps_json = json.dumps([s.model_dump(mode="json") for s in version.steps], ensure_ascii=False)
        metrics_json = json.dumps(version.metrics, ensure_ascii=False)
        with self._store.transaction_scope() as conn:
            conn.execute(
                """
                INSERT INTO workflow_versions (
                    version_id, flow_id, version, status, parent_version_id,
                    steps_json, changelog, metrics_json, risk_level, created_by, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    version.version_id,
                    version.flow_id,
                    version.version,
                    version.status,
                    version.parent_version_id,
                    steps_json,
                    version.changelog,
                    metrics_json,
                    version.risk_level,
                    version.created_by,
                    version.created_at.isoformat(),
                ),
            )
            conn.execute(
                "UPDATE workflow_templates SET updated_at = ? WHERE flow_id = ?;",
                (version.created_at.isoformat(), version.flow_id),
            )
        return version

    def update_version_and_active(
        self,
        *,
        flow_id: str,
        version_id: str,
        new_status: FlowVersionStatus,
        set_active_on_flow: bool,
        archive_other_active: bool,
        updated_at: datetime,
    ) -> WorkflowDetailDTO:
        with self._store.transaction_scope() as conn:
            if archive_other_active:
                conn.execute(
                    "UPDATE workflow_versions SET status = 'ARCHIVED' WHERE flow_id = ? AND status = 'ACTIVE' AND version_id != ?;",
                    (flow_id, version_id),
                )
            conn.execute(
                "UPDATE workflow_versions SET status = ? WHERE flow_id = ? AND version_id = ?;",
                (new_status, flow_id, version_id),
            )
            if set_active_on_flow:
                conn.execute(
                    "UPDATE workflow_templates SET active_version_id = ?, updated_at = ? WHERE flow_id = ?;",
                    (version_id, updated_at.isoformat(), flow_id),
                )
            else:
                conn.execute(
                    "UPDATE workflow_templates SET updated_at = ? WHERE flow_id = ?;",
                    (updated_at.isoformat(), flow_id),
                )
        detail = self.get_flow_detail(flow_id)
        assert detail is not None
        return detail

    def insert_ledger_entry(self, entry: LearningLedgerEntry) -> LearningLedgerEntry:
        payload_json = json.dumps(entry.payload, ensure_ascii=False)
        with self._store.transaction_scope() as conn:
            conn.execute(
                """
                INSERT INTO learning_ledgers (
                    entry_id, ledger_kind, task_id, flow_id, step_id, role_or_skill,
                    error_tag, payload_json, promoted_rule_text, created_by, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    entry.entry_id,
                    entry.ledger_kind,
                    entry.task_id,
                    entry.flow_id,
                    entry.step_id,
                    entry.role_or_skill,
                    entry.error_tag,
                    payload_json,
                    entry.promoted_rule_text,
                    entry.created_by,
                    entry.created_at.isoformat(),
                ),
            )
        return entry

    def count_ledger_by_tag(self, ledger_kind: LedgerKind, error_tag: str) -> int:
        with self._store.open_connection() as conn:
            row = conn.execute(
                "SELECT COUNT(*) AS cnt FROM learning_ledgers WHERE ledger_kind = ? AND error_tag = ?;",
                (ledger_kind, error_tag),
            ).fetchone()
            return int(row["cnt"]) if row is not None else 0

    def list_ledger_entries(
        self,
        *,
        ledger_kind: LedgerKind | None = None,
        limit: int = 100,
    ) -> list[LearningLedgerEntry]:
        bounded = max(1, min(500, int(limit)))
        with self._store.open_connection() as conn:
            if ledger_kind is not None:
                rows = conn.execute(
                    "SELECT * FROM learning_ledgers WHERE ledger_kind = ? ORDER BY created_at DESC LIMIT ?;",
                    (ledger_kind, bounded),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM learning_ledgers ORDER BY created_at DESC LIMIT ?;",
                    (bounded,),
                ).fetchall()
            return [_row_to_ledger(r) for r in rows]
