"""SQLite persistence implementation for Phase 16.5 Continuous Learning Engine."""

from __future__ import annotations

from datetime import datetime
import json
import sqlite3
from typing import Any

from core.learning.models import (
    CapabilityAssessmentRecord,
    CapabilityRecord,
    LearningCampaignRecord,
    LearningCampaignTaskRecord,
    LearningExperienceRecord,
    LearningRepositoryPort,
    SkillCompatibilityRecord,
    CampaignLimits,
)
from storage.repositories.errors import RepositoryError


def _iso_or_none(value: datetime | None) -> str | None:
    return value.isoformat() if value is not None else None


def _parse_dt(raw: str | None) -> datetime | None:
    if not raw:
        return None
    return datetime.fromisoformat(raw)


def _row_to_experience(row: sqlite3.Row) -> LearningExperienceRecord:
    return LearningExperienceRecord(
        experience_id=row["experience_id"],
        idempotency_key=row["idempotency_key"],
        task_id=row["task_id"],
        run_id=row["run_id"],
        retrospective_id=row["retrospective_id"],
        campaign_id=row["campaign_id"],
        campaign_task_id=row["campaign_task_id"],
        department=row["department"],
        agent_ids=json.loads(row["agent_ids_json"] or "[]"),
        provider_id=row["provider_id"],
        model_id=row["model_id"],
        classification=row["classification"],
        task_status=row["task_status"],
        qa_status=row["qa_status"],
        capability_tags=json.loads(row["capability_tags_json"] or "[]"),
        tools_used=json.loads(row["tools_used_json"] or "[]"),
        skills_invoked=json.loads(row["skills_invoked_json"] or "[]"),
        error_signatures=json.loads(row["error_signatures_json"] or "[]"),
        summary=row["summary"],
        lessons=json.loads(row["lessons_json"] or "[]"),
        retry_count=int(row["retry_count"] or 0),
        duration_ms=int(row["duration_ms"]) if row["duration_ms"] is not None else None,
        total_tokens=int(row["total_tokens"]) if row["total_tokens"] is not None else None,
        actual_cost_usd=float(row["actual_cost_usd"]) if row["actual_cost_usd"] is not None else None,
        telemetry_status=row["telemetry_status"],
        artifact_ids=json.loads(row["artifact_ids_json"] or "[]"),
        evidence_ids=json.loads(row["evidence_ids_json"] or "[]"),
        execution_evidence_mode=(
            row["execution_evidence_mode"]
            if "execution_evidence_mode" in row.keys() and row["execution_evidence_mode"]
            else "single_turn_synthesis"
        ),
        created_at=datetime.fromisoformat(row["created_at"]),
    )


def _row_to_capability(row: sqlite3.Row) -> CapabilityRecord:
    return CapabilityRecord(
        capability_id=row["capability_id"],
        name=row["name"],
        domain=row["domain"],
        department=row["department"],
        level=int(row["level"]),
        status=row["status"],
        gap_reason=row["gap_reason"],
        prerequisites=json.loads(row["prerequisites_json"] or "[]"),
        required_tools=json.loads(row["required_tools_json"] or "[]"),
        linked_skill_ids=json.loads(row["linked_skill_ids_json"] or "[]"),
        target_pass_rate=float(row["target_pass_rate"]),
        baseline_score=float(row["baseline_score"]) if row["baseline_score"] is not None else None,
        current_score=float(row["current_score"]) if row["current_score"] is not None else None,
        transfer_score=float(row["transfer_score"]) if row["transfer_score"] is not None else None,
        practice_count=int(row["practice_count"] or 0),
        success_count=int(row["success_count"] or 0),
        failure_count=int(row["failure_count"] or 0),
        last_practiced_at=_parse_dt(row["last_practiced_at"]),
        last_verified_at=_parse_dt(row["last_verified_at"]),
        evidence_summary=row["evidence_summary"] or "",
        updated_at=datetime.fromisoformat(row["updated_at"]),
    )


def _row_to_assessment(row: sqlite3.Row) -> CapabilityAssessmentRecord:
    return CapabilityAssessmentRecord(
        assessment_id=row["assessment_id"],
        scope=row["scope"],
        assessed_by=row["assessed_by"],
        snapshot=json.loads(row["snapshot_json"] or "{}"),
        created_at=datetime.fromisoformat(row["created_at"]),
    )


def _row_to_campaign(row: sqlite3.Row) -> LearningCampaignRecord:
    return LearningCampaignRecord(
        campaign_id=row["campaign_id"],
        title=row["title"],
        goal=row["goal"],
        status=row["status"],
        target_departments=json.loads(row["target_departments_json"] or "[]"),
        target_capability_ids=json.loads(row["target_capability_ids_json"] or "[]"),
        limits=CampaignLimits.model_validate(json.loads(row["limits_json"] or "{}")),
        checkpoint=json.loads(row["checkpoint_json"] or "{}"),
        progress=json.loads(row["progress_json"] or "{}"),
        pause_reason=row["pause_reason"],
        approval_id=row["approval_id"],
        created_by=row["created_by"],
        created_at=datetime.fromisoformat(row["created_at"]),
        updated_at=datetime.fromisoformat(row["updated_at"]),
        completed_at=_parse_dt(row["completed_at"]),
    )


def _row_to_campaign_task(row: sqlite3.Row) -> LearningCampaignTaskRecord:
    return LearningCampaignTaskRecord(
        campaign_task_id=row["campaign_task_id"],
        campaign_id=row["campaign_id"],
        wave_number=int(row["wave_number"]),
        sequence_index=int(row["sequence_index"]),
        stage=row["stage"],
        department=row["department"],
        capability_id=row["capability_id"],
        dedup_fingerprint=row["dedup_fingerprint"],
        title=row["title"],
        prompt=row["prompt"],
        expected_outputs=json.loads(row["expected_outputs_json"] or "[]"),
        acceptance_criteria=json.loads(row["acceptance_criteria_json"] or "[]"),
        execution_evidence_mode=(
            row["execution_evidence_mode"]
            if "execution_evidence_mode" in row.keys() and row["execution_evidence_mode"]
            else "single_turn_synthesis"
        ),
        status=row["status"],
        attempt_count=int(row["attempt_count"] or 0),
        runtime_task_id=row["runtime_task_id"],
        experience_id=row["experience_id"],
        skill_id=row["skill_id"],
        outcome_summary=row["outcome_summary"] or "",
        tokens_used=int(row["tokens_used"]) if row["tokens_used"] is not None else None,
        error_message=row["error_message"],
        created_at=datetime.fromisoformat(row["created_at"]),
        updated_at=datetime.fromisoformat(row["updated_at"]),
    )


def _row_to_compat(row: sqlite3.Row) -> SkillCompatibilityRecord:
    return SkillCompatibilityRecord(
        skill_id=row["skill_id"],
        skill_version=row["skill_version"],
        provider_id=row["provider_id"],
        model_id=row["model_id"],
        status=row["status"],
        notes=row["notes"] or "",
        last_verified_at=_parse_dt(row["last_verified_at"]),
        evidence_ref=row["evidence_ref"],
    )


class SQLiteLearningRepository(LearningRepositoryPort):
    """Thread-safe SQLite repository backing experiences, capabilities, campaigns, and compatibility."""

    def __init__(self, store: Any) -> None:
        """Bind repository to SQLiteRepositoryStore."""
        self._store = store

    def upsert_experience(self, record: LearningExperienceRecord) -> tuple[LearningExperienceRecord, bool]:
        """Insert a LearningExperienceRecord once per idempotency_key."""
        try:
            with self._store.transaction_scope() as conn:
                existing = conn.execute(
                    "SELECT * FROM learning_experiences WHERE idempotency_key = ?;",
                    (record.idempotency_key,),
                ).fetchone()
                if existing is not None:
                    return _row_to_experience(existing), False
                conn.execute(
                    """
                    INSERT INTO learning_experiences (
                        experience_id, idempotency_key, task_id, run_id, retrospective_id,
                        campaign_id, campaign_task_id, department, agent_ids_json,
                        provider_id, model_id, classification, task_status, qa_status,
                        capability_tags_json, tools_used_json, skills_invoked_json,
                        error_signatures_json, summary, lessons_json, retry_count,
                        duration_ms, total_tokens, actual_cost_usd, telemetry_status,
                        artifact_ids_json, evidence_ids_json, execution_evidence_mode, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                    """,
                    (
                        record.experience_id,
                        record.idempotency_key,
                        record.task_id,
                        record.run_id,
                        record.retrospective_id,
                        record.campaign_id,
                        record.campaign_task_id,
                        record.department,
                        json.dumps(record.agent_ids, ensure_ascii=False),
                        record.provider_id,
                        record.model_id,
                        record.classification,
                        record.task_status,
                        record.qa_status,
                        json.dumps(record.capability_tags, ensure_ascii=False),
                        json.dumps(record.tools_used, ensure_ascii=False),
                        json.dumps(record.skills_invoked, ensure_ascii=False),
                        json.dumps(record.error_signatures, ensure_ascii=False),
                        record.summary,
                        json.dumps(record.lessons, ensure_ascii=False),
                        record.retry_count,
                        record.duration_ms,
                        record.total_tokens,
                        record.actual_cost_usd,
                        record.telemetry_status,
                        json.dumps(record.artifact_ids, ensure_ascii=False),
                        json.dumps(record.evidence_ids, ensure_ascii=False),
                        record.execution_evidence_mode,
                        record.created_at.isoformat(),
                    ),
                )
            return record, True
        except sqlite3.Error as exc:
            raise RepositoryError("LEARNING_EXPERIENCE_WRITE_FAILED", str(exc)) from exc

    def list_experiences(
        self,
        *,
        department: str | None = None,
        classification: str | None = None,
        campaign_id: str | None = None,
        limit: int = 100,
    ) -> list[LearningExperienceRecord]:
        clauses: list[str] = []
        params: list[Any] = []
        if department:
            clauses.append("department = ?")
            params.append(department)
        if classification:
            clauses.append("classification = ?")
            params.append(classification)
        if campaign_id:
            clauses.append("campaign_id = ?")
            params.append(campaign_id)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        sql = f"SELECT * FROM learning_experiences {where} ORDER BY created_at DESC LIMIT ?;"
        params.append(max(1, min(1000, int(limit))))
        with self._store.open_connection() as conn:
            rows = conn.execute(sql, params).fetchall()
            return [_row_to_experience(r) for r in rows]

    def upsert_capability(self, record: CapabilityRecord) -> CapabilityRecord:
        try:
            with self._store.transaction_scope() as conn:
                conn.execute(
                    """
                    INSERT INTO capabilities (
                        capability_id, name, domain, department, level, status, gap_reason,
                        prerequisites_json, required_tools_json, linked_skill_ids_json,
                        target_pass_rate, baseline_score, current_score, transfer_score,
                        practice_count, success_count, failure_count,
                        last_practiced_at, last_verified_at, evidence_summary, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(capability_id) DO UPDATE SET
                        name = excluded.name,
                        domain = excluded.domain,
                        department = excluded.department,
                        level = excluded.level,
                        status = excluded.status,
                        gap_reason = excluded.gap_reason,
                        prerequisites_json = excluded.prerequisites_json,
                        required_tools_json = excluded.required_tools_json,
                        linked_skill_ids_json = excluded.linked_skill_ids_json,
                        target_pass_rate = excluded.target_pass_rate,
                        baseline_score = excluded.baseline_score,
                        current_score = excluded.current_score,
                        transfer_score = excluded.transfer_score,
                        practice_count = excluded.practice_count,
                        success_count = excluded.success_count,
                        failure_count = excluded.failure_count,
                        last_practiced_at = excluded.last_practiced_at,
                        last_verified_at = excluded.last_verified_at,
                        evidence_summary = excluded.evidence_summary,
                        updated_at = excluded.updated_at;
                    """,
                    (
                        record.capability_id,
                        record.name,
                        record.domain,
                        record.department,
                        record.level,
                        record.status,
                        record.gap_reason,
                        json.dumps(record.prerequisites, ensure_ascii=False),
                        json.dumps(record.required_tools, ensure_ascii=False),
                        json.dumps(record.linked_skill_ids, ensure_ascii=False),
                        record.target_pass_rate,
                        record.baseline_score,
                        record.current_score,
                        record.transfer_score,
                        record.practice_count,
                        record.success_count,
                        record.failure_count,
                        _iso_or_none(record.last_practiced_at),
                        _iso_or_none(record.last_verified_at),
                        record.evidence_summary,
                        record.updated_at.isoformat(),
                    ),
                )
            return record
        except sqlite3.Error as exc:
            raise RepositoryError("CAPABILITY_WRITE_FAILED", str(exc)) from exc

    def get_capability(self, capability_id: str) -> CapabilityRecord | None:
        with self._store.open_connection() as conn:
            row = conn.execute(
                "SELECT * FROM capabilities WHERE capability_id = ?;",
                (capability_id,),
            ).fetchone()
            return _row_to_capability(row) if row is not None else None

    def list_capabilities(
        self,
        *,
        department: str | None = None,
        level: int | None = None,
        status: str | None = None,
    ) -> list[CapabilityRecord]:
        clauses: list[str] = []
        params: list[Any] = []
        if department:
            clauses.append("department = ?")
            params.append(department)
        if level is not None:
            clauses.append("level = ?")
            params.append(int(level))
        if status:
            clauses.append("status = ?")
            params.append(status)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        sql = f"SELECT * FROM capabilities {where} ORDER BY level ASC, department ASC, capability_id ASC;"
        with self._store.open_connection() as conn:
            rows = conn.execute(sql, params).fetchall()
            return [_row_to_capability(r) for r in rows]

    def insert_assessment(self, record: CapabilityAssessmentRecord) -> CapabilityAssessmentRecord:
        try:
            with self._store.transaction_scope() as conn:
                conn.execute(
                    """
                    INSERT INTO capability_assessments (
                        assessment_id, scope, assessed_by, snapshot_json, created_at
                    ) VALUES (?, ?, ?, ?, ?);
                    """,
                    (
                        record.assessment_id,
                        record.scope,
                        record.assessed_by,
                        json.dumps(record.snapshot, ensure_ascii=False),
                        record.created_at.isoformat(),
                    ),
                )
            return record
        except sqlite3.Error as exc:
            raise RepositoryError("ASSESSMENT_WRITE_FAILED", str(exc)) from exc

    def get_latest_assessment(self) -> CapabilityAssessmentRecord | None:
        with self._store.open_connection() as conn:
            row = conn.execute(
                "SELECT * FROM capability_assessments ORDER BY created_at DESC LIMIT 1;"
            ).fetchone()
            return _row_to_assessment(row) if row is not None else None

    def save_campaign(self, campaign: LearningCampaignRecord) -> LearningCampaignRecord:
        try:
            with self._store.transaction_scope() as conn:
                conn.execute(
                    """
                    INSERT INTO learning_campaigns (
                        campaign_id, title, goal, status, target_departments_json,
                        target_capability_ids_json, limits_json, checkpoint_json,
                        progress_json, pause_reason, approval_id, created_by,
                        created_at, updated_at, completed_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(campaign_id) DO UPDATE SET
                        title = excluded.title,
                        goal = excluded.goal,
                        status = excluded.status,
                        target_departments_json = excluded.target_departments_json,
                        target_capability_ids_json = excluded.target_capability_ids_json,
                        limits_json = excluded.limits_json,
                        checkpoint_json = excluded.checkpoint_json,
                        progress_json = excluded.progress_json,
                        pause_reason = excluded.pause_reason,
                        approval_id = excluded.approval_id,
                        updated_at = excluded.updated_at,
                        completed_at = excluded.completed_at;
                    """,
                    (
                        campaign.campaign_id,
                        campaign.title,
                        campaign.goal,
                        campaign.status,
                        json.dumps(campaign.target_departments, ensure_ascii=False),
                        json.dumps(campaign.target_capability_ids, ensure_ascii=False),
                        json.dumps(campaign.limits.model_dump(mode="json"), ensure_ascii=False),
                        json.dumps(campaign.checkpoint, ensure_ascii=False),
                        json.dumps(campaign.progress, ensure_ascii=False),
                        campaign.pause_reason,
                        campaign.approval_id,
                        campaign.created_by,
                        campaign.created_at.isoformat(),
                        campaign.updated_at.isoformat(),
                        _iso_or_none(campaign.completed_at),
                    ),
                )
            return campaign
        except sqlite3.Error as exc:
            raise RepositoryError("CAMPAIGN_WRITE_FAILED", str(exc)) from exc

    def get_campaign(self, campaign_id: str) -> LearningCampaignRecord | None:
        with self._store.open_connection() as conn:
            row = conn.execute(
                "SELECT * FROM learning_campaigns WHERE campaign_id = ?;",
                (campaign_id,),
            ).fetchone()
            return _row_to_campaign(row) if row is not None else None

    def list_campaigns(
        self,
        *,
        status: str | None = None,
        limit: int = 50,
    ) -> list[LearningCampaignRecord]:
        sql = (
            "SELECT * FROM learning_campaigns WHERE status = ? ORDER BY updated_at DESC LIMIT ?;"
            if status
            else "SELECT * FROM learning_campaigns ORDER BY updated_at DESC LIMIT ?;"
        )
        params: list[Any] = [status, max(1, int(limit))] if status else [max(1, int(limit))]
        with self._store.open_connection() as conn:
            rows = conn.execute(sql, params).fetchall()
            return [_row_to_campaign(r) for r in rows]

    def upsert_campaign_task(
        self,
        task: LearningCampaignTaskRecord,
    ) -> tuple[LearningCampaignTaskRecord, bool]:
        try:
            with self._store.transaction_scope() as conn:
                existing = conn.execute(
                    "SELECT * FROM learning_campaign_tasks WHERE campaign_id = ? AND dedup_fingerprint = ?;",
                    (task.campaign_id, task.dedup_fingerprint),
                ).fetchone()
                if existing is not None:
                    return _row_to_campaign_task(existing), False
                conn.execute(
                    """
                    INSERT INTO learning_campaign_tasks (
                        campaign_task_id, campaign_id, wave_number, sequence_index, stage,
                        department, capability_id, dedup_fingerprint, title, prompt,
                        expected_outputs_json, acceptance_criteria_json, execution_evidence_mode, status,
                        attempt_count, runtime_task_id, experience_id, skill_id,
                        outcome_summary, tokens_used, error_message, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                    """,
                    (
                        task.campaign_task_id,
                        task.campaign_id,
                        task.wave_number,
                        task.sequence_index,
                        task.stage,
                        task.department,
                        task.capability_id,
                        task.dedup_fingerprint,
                        task.title,
                        task.prompt,
                        json.dumps(task.expected_outputs, ensure_ascii=False),
                        json.dumps(task.acceptance_criteria, ensure_ascii=False),
                        task.execution_evidence_mode,
                        task.status,
                        task.attempt_count,
                        task.runtime_task_id,
                        task.experience_id,
                        task.skill_id,
                        task.outcome_summary,
                        task.tokens_used,
                        task.error_message,
                        task.created_at.isoformat(),
                        task.updated_at.isoformat(),
                    ),
                )
            return task, True
        except sqlite3.Error as exc:
            raise RepositoryError("CAMPAIGN_TASK_WRITE_FAILED", str(exc)) from exc

    def update_campaign_task(self, task: LearningCampaignTaskRecord) -> LearningCampaignTaskRecord:
        try:
            with self._store.transaction_scope() as conn:
                conn.execute(
                    """
                    UPDATE learning_campaign_tasks SET
                        status = ?,
                        attempt_count = ?,
                        runtime_task_id = ?,
                        experience_id = ?,
                        skill_id = ?,
                        outcome_summary = ?,
                        tokens_used = ?,
                        error_message = ?,
                        updated_at = ?
                    WHERE campaign_task_id = ?;
                    """,
                    (
                        task.status,
                        task.attempt_count,
                        task.runtime_task_id,
                        task.experience_id,
                        task.skill_id,
                        task.outcome_summary,
                        task.tokens_used,
                        task.error_message,
                        task.updated_at.isoformat(),
                        task.campaign_task_id,
                    ),
                )
            return task
        except sqlite3.Error as exc:
            raise RepositoryError("CAMPAIGN_TASK_UPDATE_FAILED", str(exc)) from exc

    def list_campaign_tasks(self, campaign_id: str) -> list[LearningCampaignTaskRecord]:
        with self._store.open_connection() as conn:
            rows = conn.execute(
                """
                SELECT * FROM learning_campaign_tasks
                WHERE campaign_id = ?
                ORDER BY wave_number ASC, sequence_index ASC, created_at ASC;
                """,
                (campaign_id,),
            ).fetchall()
            return [_row_to_campaign_task(r) for r in rows]

    def upsert_skill_compatibility(self, record: SkillCompatibilityRecord) -> SkillCompatibilityRecord:
        try:
            with self._store.transaction_scope() as conn:
                conn.execute(
                    """
                    INSERT INTO skill_compatibility_matrix (
                        skill_id, skill_version, provider_id, model_id, status,
                        notes, last_verified_at, evidence_ref
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(skill_id, skill_version, provider_id, model_id) DO UPDATE SET
                        status = excluded.status,
                        notes = excluded.notes,
                        last_verified_at = excluded.last_verified_at,
                        evidence_ref = excluded.evidence_ref;
                    """,
                    (
                        record.skill_id,
                        record.skill_version,
                        record.provider_id,
                        record.model_id,
                        record.status,
                        record.notes,
                        _iso_or_none(record.last_verified_at),
                        record.evidence_ref,
                    ),
                )
            return record
        except sqlite3.Error as exc:
            raise RepositoryError("SKILL_COMPAT_WRITE_FAILED", str(exc)) from exc

    def list_skill_compatibility(
        self,
        *,
        skill_id: str | None = None,
        provider_id: str | None = None,
    ) -> list[SkillCompatibilityRecord]:
        clauses: list[str] = []
        params: list[Any] = []
        if skill_id:
            clauses.append("skill_id = ?")
            params.append(skill_id)
        if provider_id:
            clauses.append("provider_id = ?")
            params.append(provider_id)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        sql = f"SELECT * FROM skill_compatibility_matrix {where} ORDER BY skill_id ASC, provider_id ASC;"
        with self._store.open_connection() as conn:
            rows = conn.execute(sql, params).fetchall()
            return [_row_to_compat(r) for r in rows]

    def get_learning_overview_counts(self) -> dict[str, Any]:
        with self._store.open_connection() as conn:
            exp_rows = conn.execute(
                "SELECT classification, COUNT(*) FROM learning_experiences GROUP BY classification;"
            ).fetchall()
            cap_rows = conn.execute(
                "SELECT status, COUNT(*) FROM capabilities GROUP BY status;"
            ).fetchall()
            cmp_rows = conn.execute(
                "SELECT status, COUNT(*) FROM learning_campaigns GROUP BY status;"
            ).fetchall()
            skill_total = int(conn.execute("SELECT COUNT(*) FROM skill_packages;").fetchone()[0])
            skill_approved = int(
                conn.execute("SELECT COUNT(*) FROM skill_active_pointers;").fetchone()[0]
            )
            skill_cand = int(
                conn.execute(
                    "SELECT COUNT(*) FROM skill_packages WHERE lifecycle_status IN ('DRAFT','CANDIDATE','UNDER_REVIEW');"
                ).fetchone()[0]
            )
            imp_count = int(conn.execute("SELECT COUNT(*) FROM improvement_suggestions;").fetchone()[0])
            knw_count = int(conn.execute("SELECT COUNT(*) FROM knowledge_entries;").fetchone()[0])
            tok_row = conn.execute(
                "SELECT SUM(total_tokens), COUNT(total_tokens) FROM resource_ledger_entries WHERE total_tokens IS NOT NULL;"
            ).fetchone()
            cost_row = conn.execute(
                "SELECT SUM(actual_cost_usd), COUNT(actual_cost_usd) FROM resource_ledger_entries WHERE actual_cost_usd IS NOT NULL;"
            ).fetchone()
            total_tokens = int(tok_row[0]) if tok_row and tok_row[1] and tok_row[0] is not None else None
            total_cost = float(cost_row[0]) if cost_row and cost_row[1] and cost_row[0] is not None else None

            exp_map = {str(r[0]): int(r[1]) for r in exp_rows}
            cap_map = {str(r[0]): int(r[1]) for r in cap_rows}
            cmp_map = {str(r[0]): int(r[1]) for r in cmp_rows}
            return {
                "experience_count": sum(exp_map.values()),
                "experiences_by_classification": exp_map,
                "capability_count": sum(cap_map.values()),
                "capabilities_by_status": cap_map,
                "campaign_count": sum(cmp_map.values()),
                "campaigns_by_status": cmp_map,
                "skill_package_count": skill_total,
                "approved_skill_count": skill_approved,
                "candidate_skill_count": skill_cand,
                "improvement_suggestion_count": imp_count,
                "knowledge_entry_count": knw_count,
                "total_measured_tokens": total_tokens,
                "total_actual_cost_usd": total_cost,
            }
