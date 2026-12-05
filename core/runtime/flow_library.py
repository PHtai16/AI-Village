"""Pure domain models & service for Versioned Flow Library and 2-Ledger Learning."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal, Protocol, runtime_checkable
import uuid

from pydantic import BaseModel, ConfigDict, Field

FlowVersionStatus = Literal["DRAFT", "TESTING", "VERIFIED", "ACTIVE", "ARCHIVED"]
FlowRiskLevel = Literal["LOW", "MEDIUM", "HIGH"]
LedgerKind = Literal["TECHNICAL_ERROR", "QUALITY_FEEDBACK"]

VALID_FLOW_TRANSITIONS: dict[FlowVersionStatus, frozenset[FlowVersionStatus]] = {
    "DRAFT": frozenset({"TESTING", "VERIFIED", "ACTIVE", "ARCHIVED"}),
    "TESTING": frozenset({"VERIFIED", "ACTIVE", "ARCHIVED"}),
    "VERIFIED": frozenset({"ACTIVE", "ARCHIVED"}),
    "ACTIVE": frozenset({"ARCHIVED"}),
    "ARCHIVED": frozenset({"ACTIVE"}),
}


def _now_utc() -> datetime:
    return datetime.now(timezone.utc)


def _new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:14]}"


def _next_minor_semver(existing_versions: list[str]) -> str:
    best_major = 1
    best_minor = 0
    best_patch = 0
    found = False
    for raw in existing_versions:
        cleaned = raw.strip().lstrip("vV")
        parts = cleaned.split(".")
        try:
            major = int(parts[0])
            minor = int(parts[1]) if len(parts) > 1 else 0
            patch = int(parts[2]) if len(parts) > 2 else 0
        except ValueError:
            continue
        if not found or (major, minor, patch) > (best_major, best_minor, best_patch):
            best_major, best_minor, best_patch = major, minor, patch
            found = True
    if not found:
        return "1.0.0"
    return f"{best_major}.{best_minor + 1}.0"


class FlowStepSpec(BaseModel):
    """Single executable Role -> Subagent -> Skill step inside a reusable workflow."""

    model_config = ConfigDict(extra="forbid")

    step_id: str = Field(min_length=1, max_length=64)
    title: str = Field(min_length=1, max_length=200)
    role_department: str = Field(default="orchestration", min_length=1, max_length=64)
    subagent_id: str | None = Field(default=None, max_length=80)
    skills: list[str] = Field(default_factory=list, max_length=16)
    description: str = Field(default="", max_length=2000)
    depends_on: list[str] = Field(default_factory=list, max_length=32)
    expected_outputs: list[str] = Field(default_factory=list, max_length=16)
    human_checkpoint: bool = False


class WorkflowVersionRecord(BaseModel):
    """Immutable version snapshot for a reusable Flow template."""

    model_config = ConfigDict(extra="forbid")

    version_id: str
    flow_id: str
    version: str
    status: FlowVersionStatus
    parent_version_id: str | None = None
    steps: list[FlowStepSpec] = Field(default_factory=list)
    changelog: str = ""
    metrics: dict[str, Any] = Field(default_factory=dict)
    risk_level: FlowRiskLevel = "LOW"
    created_by: str
    created_at: datetime


class WorkflowTemplateRecord(BaseModel):
    """Top-level Flow library entry pointing to an immutable active version."""

    model_config = ConfigDict(extra="forbid")

    flow_id: str
    name: str = Field(min_length=1, max_length=200)
    description: str = ""
    active_version_id: str | None = None
    source_task_id: str | None = None
    created_by: str
    created_at: datetime
    updated_at: datetime


class WorkflowSummaryDTO(BaseModel):
    """Summary card item for Flow Library listing."""

    model_config = ConfigDict(extra="forbid")

    flow: WorkflowTemplateRecord
    active_version: WorkflowVersionRecord | None = None
    version_count: int = Field(ge=0)


class WorkflowDetailDTO(BaseModel):
    """Full Flow record paired with ordered version history."""

    model_config = ConfigDict(extra="forbid")

    flow: WorkflowTemplateRecord
    active_version: WorkflowVersionRecord | None = None
    versions: list[WorkflowVersionRecord] = Field(default_factory=list)


class LearningLedgerEntry(BaseModel):
    """Persisted record in either Technical Error Ledger or Quality Feedback Ledger."""

    model_config = ConfigDict(extra="forbid")

    entry_id: str
    ledger_kind: LedgerKind
    task_id: str | None = None
    flow_id: str | None = None
    step_id: str | None = None
    role_or_skill: str = ""
    error_tag: str = Field(min_length=1, max_length=80)
    payload: dict[str, Any] = Field(default_factory=dict)
    promoted_rule_text: str | None = None
    created_by: str
    created_at: datetime


class AutoRuleSuggestion(BaseModel):
    """Suggested rule promotion emitted when a quality error tag repeats >= 2 times."""

    model_config = ConfigDict(extra="forbid")

    error_tag: str
    repeat_count: int = Field(ge=2)
    target_scope: Literal["channel", "skill", "flow"]
    suggested_rule: str
    self_check_line: str


class QualityFeedbackOutcome(BaseModel):
    """Recorded feedback entry plus optional auto-rule escalation suggestion."""

    model_config = ConfigDict(extra="forbid")

    entry: LearningLedgerEntry
    repeat_count: int = Field(ge=1)
    auto_rule_suggestion: AutoRuleSuggestion | None = None


@runtime_checkable
class FlowLibraryRepository(Protocol):
    """Storage protocol for Flows, immutable Versions, and Learning Ledgers."""

    def insert_flow_with_version(
        self,
        flow: WorkflowTemplateRecord,
        version: WorkflowVersionRecord,
    ) -> WorkflowTemplateRecord:
        """Persist new Flow template paired with its initial version."""

    def list_flows(self, *, query: str | None = None) -> list[WorkflowSummaryDTO]:
        """List saved workflows optionally filtered by query text."""

    def get_flow_detail(self, flow_id: str) -> WorkflowDetailDTO | None:
        """Return Flow template, active version, and full version history."""

    def insert_version(self, version: WorkflowVersionRecord) -> WorkflowVersionRecord:
        """Append a new immutable DRAFT version to an existing workflow."""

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
        """Transition a version status and optionally atomically switch active_version_id."""

    def insert_ledger_entry(self, entry: LearningLedgerEntry) -> LearningLedgerEntry:
        """Persist one entry in Technical Error or Quality Feedback ledger."""

    def count_ledger_by_tag(self, ledger_kind: LedgerKind, error_tag: str) -> int:
        """Return exact count of ledger entries sharing ``ledger_kind`` and ``error_tag``."""

    def list_ledger_entries(
        self,
        *,
        ledger_kind: LedgerKind | None = None,
        limit: int = 100,
    ) -> list[LearningLedgerEntry]:
        """List recent ledger entries filtered optionally by kind."""


class FlowLibraryService:
    """Domain orchestrator enforcing safe Flow versioning, rollback, and repeat-error learning."""

    def __init__(self, repo: FlowLibraryRepository) -> None:
        self._repo = repo

    def create_flow(
        self,
        *,
        name: str,
        description: str = "",
        steps: list[FlowStepSpec],
        created_by: str,
        source_task_id: str | None = None,
        activate: bool = True,
        metrics: dict[str, Any] | None = None,
        now: datetime | None = None,
    ) -> WorkflowDetailDTO:
        """Create a new Flow template with immutable initial ``1.0.0`` version."""
        cleaned_name = name.strip()
        if not cleaned_name:
            raise ValueError("Flow name must not be blank.")
        if not steps:
            raise ValueError("Flow must contain at least one step.")
        ts = now or _now_utc()
        flow_id = _new_id("flow")
        ver_id = _new_id("fver")
        status: FlowVersionStatus = "ACTIVE" if activate else "DRAFT"
        flow = WorkflowTemplateRecord(
            flow_id=flow_id,
            name=cleaned_name[:200],
            description=description.strip()[:1000],
            active_version_id=ver_id if activate else None,
            source_task_id=source_task_id,
            created_by=created_by,
            created_at=ts,
            updated_at=ts,
        )
        version = WorkflowVersionRecord(
            version_id=ver_id,
            flow_id=flow_id,
            version="1.0.0",
            status=status,
            parent_version_id=None,
            steps=list(steps),
            changelog="Initial confirmed workflow version.",
            metrics=dict(metrics or {}),
            risk_level="LOW",
            created_by=created_by,
            created_at=ts,
        )
        self._repo.insert_flow_with_version(flow, version)
        detail = self._repo.get_flow_detail(flow_id)
        assert detail is not None
        return detail

    def save_flow_from_task(
        self,
        *,
        task_id: str,
        task_title: str,
        plan_steps: list[Any],
        step_agent_map: dict[str, str],
        agent_info_map: dict[str, tuple[str, list[str]]],
        name: str | None = None,
        description: str = "",
        created_by: str,
        activate: bool = True,
        now: datetime | None = None,
    ) -> WorkflowDetailDTO:
        """Extract ordered Role -> Subagent -> Skill steps from a completed/valid Task plan."""
        flow_steps: list[FlowStepSpec] = []
        for s in plan_steps:
            agent_id = step_agent_map.get(s.step_id) or (s.proposed_agent_ids[0] if s.proposed_agent_ids else None)
            dept, skills = agent_info_map.get(agent_id or "", ("orchestration", []))
            norm_outputs = [
                p.replace(f"workspace/{task_id}/", "workspace/{task_id}/")
                for p in list(s.expected_outputs)[:16]
            ]
            flow_steps.append(
                FlowStepSpec(
                    step_id=s.step_id,
                    title=s.title[:200],
                    role_department=dept,
                    subagent_id=agent_id,
                    skills=list(skills or s.required_capabilities)[:16],
                    description=s.description[:2000],
                    depends_on=list(s.depends_on)[:32],
                    expected_outputs=norm_outputs,
                    human_checkpoint=bool(getattr(s, "requires_human_approval", False)),
                )
            )
        resolved_name = (name or "").strip() or f"Flow: {task_title[:140]}"
        return self.create_flow(
            name=resolved_name,
            description=description or f"Extracted cleanly from verified task {task_id}.",
            steps=flow_steps,
            created_by=created_by,
            source_task_id=task_id,
            activate=activate,
            metrics={"source_step_count": len(flow_steps)},
            now=now,
        )

    def list_flows(self, *, query: str | None = None) -> list[WorkflowSummaryDTO]:
        """List Flow summaries filtered optionally by substring query."""
        return self._repo.list_flows(query=query)

    def get_flow(self, flow_id: str) -> WorkflowDetailDTO:
        """Load full Flow detail or raise KeyError when missing."""
        detail = self._repo.get_flow_detail(flow_id)
        if detail is None:
            raise KeyError(f"Flow '{flow_id}' not found.")
        return detail

    def create_draft_version(
        self,
        *,
        flow_id: str,
        steps: list[FlowStepSpec],
        changelog: str,
        created_by: str,
        risk_level: FlowRiskLevel = "LOW",
        metrics: dict[str, Any] | None = None,
        now: datetime | None = None,
    ) -> WorkflowDetailDTO:
        """Create a new immutable DRAFT version without altering any currently ACTIVE version."""
        if not steps:
            raise ValueError("Draft version requires at least one step.")
        detail = self.get_flow(flow_id)
        next_ver = _next_minor_semver([v.version for v in detail.versions])
        parent_id = detail.active_version.version_id if detail.active_version else (detail.versions[0].version_id if detail.versions else None)
        draft = WorkflowVersionRecord(
            version_id=_new_id("fver"),
            flow_id=flow_id,
            version=next_ver,
            status="DRAFT",
            parent_version_id=parent_id,
            steps=list(steps),
            changelog=changelog.strip()[:1000] or f"Draft upgrade {next_ver}",
            metrics=dict(metrics or {}),
            risk_level=risk_level,
            created_by=created_by,
            created_at=now or _now_utc(),
        )
        self._repo.insert_version(draft)
        return self.get_flow(flow_id)

    def transition_version_status(
        self,
        *,
        flow_id: str,
        version_id: str,
        target_status: FlowVersionStatus,
        actor_id: str,
        human_approved: bool = False,
        now: datetime | None = None,
    ) -> WorkflowDetailDTO:
        """Promote, test, verify, archive, or rollback a version under safety guards."""
        detail = self.get_flow(flow_id)
        target = next((v for v in detail.versions if v.version_id == version_id), None)
        if target is None:
            raise KeyError(f"Version '{version_id}' not found in Flow '{flow_id}'.")
        if target.status == target_status:
            return detail
        allowed = VALID_FLOW_TRANSITIONS.get(target.status, frozenset())
        if target_status not in allowed:
            raise ValueError(f"Invalid Flow version transition '{target.status}' -> '{target_status}'.")
        if target_status == "ACTIVE" and target.risk_level == "HIGH" and not human_approved:
            raise ValueError("High-risk Flow improvement requires explicit human confirmation before activation.")
        return self._repo.update_version_and_active(
            flow_id=flow_id,
            version_id=version_id,
            new_status=target_status,
            set_active_on_flow=(target_status == "ACTIVE"),
            archive_other_active=(target_status == "ACTIVE"),
            updated_at=now or _now_utc(),
        )

    def rollback_version(
        self,
        *,
        flow_id: str,
        target_version_id: str,
        actor_id: str,
        now: datetime | None = None,
    ) -> WorkflowDetailDTO:
        """Activate a prior verified/archived version cleanly and archive the current ACTIVE version."""
        return self.transition_version_status(
            flow_id=flow_id,
            version_id=target_version_id,
            target_status="ACTIVE",
            actor_id=actor_id,
            human_approved=True,
            now=now,
        )

    def record_technical_error(
        self,
        *,
        error_tag: str,
        where_failed: str,
        root_cause: str,
        fix_applied: str,
        prevention_rule: str,
        actor_id: str,
        task_id: str | None = None,
        flow_id: str | None = None,
        step_id: str | None = None,
        role_or_skill: str = "",
        now: datetime | None = None,
    ) -> LearningLedgerEntry:
        """Persist a 4-field technical runtime error entry for pre-run lookup."""
        tag = error_tag.strip()
        if not tag:
            raise ValueError("error_tag must not be blank.")
        entry = LearningLedgerEntry(
            entry_id=_new_id("lerr"),
            ledger_kind="TECHNICAL_ERROR",
            task_id=task_id,
            flow_id=flow_id,
            step_id=step_id,
            role_or_skill=role_or_skill.strip()[:120],
            error_tag=tag[:80],
            payload={
                "where_failed": where_failed.strip()[:500],
                "root_cause": root_cause.strip()[:800],
                "fix_applied": fix_applied.strip()[:800],
                "prevention_rule": prevention_rule.strip()[:800],
            },
            promoted_rule_text=prevention_rule.strip()[:800] or None,
            created_by=actor_id,
            created_at=now or _now_utc(),
        )
        return self._repo.insert_ledger_entry(entry)

    def record_quality_feedback(
        self,
        *,
        error_tag: str,
        complaint: str,
        fix_applied: str,
        actor_id: str,
        scope: Literal["channel", "skill", "flow"] = "skill",
        role_or_skill: str = "",
        task_id: str | None = None,
        flow_id: str | None = None,
        now: datetime | None = None,
    ) -> QualityFeedbackOutcome:
        """Record quality critique and propose a mandatory self-check rule on >=2 repeats."""
        tag = error_tag.strip()
        if not tag:
            raise ValueError("error_tag must not be blank.")
        prior_count = self._repo.count_ledger_by_tag("QUALITY_FEEDBACK", tag)
        repeat_count = prior_count + 1
        suggested_rule: str | None = None
        suggestion: AutoRuleSuggestion | None = None
        if repeat_count >= 2:
            rule_body = f"[{tag}] {fix_applied.strip() or complaint.strip()}"[:400]
            self_check = f"Tự kiểm trước khi bàn giao: xác nhận KHÔNG lặp lỗi '{tag}' ({rule_body[:140]})."
            suggested_rule = f"{rule_body} | {self_check}"
            suggestion = AutoRuleSuggestion(
                error_tag=tag,
                repeat_count=repeat_count,
                target_scope=scope,
                suggested_rule=rule_body,
                self_check_line=self_check,
            )
        entry = LearningLedgerEntry(
            entry_id=_new_id("lqfb"),
            ledger_kind="QUALITY_FEEDBACK",
            task_id=task_id,
            flow_id=flow_id,
            step_id=None,
            role_or_skill=role_or_skill.strip()[:120],
            error_tag=tag[:80],
            payload={
                "complaint": complaint.strip()[:800],
                "fix_applied": fix_applied.strip()[:800],
                "scope": scope,
            },
            promoted_rule_text=suggested_rule,
            created_by=actor_id,
            created_at=now or _now_utc(),
        )
        persisted = self._repo.insert_ledger_entry(entry)
        return QualityFeedbackOutcome(
            entry=persisted,
            repeat_count=repeat_count,
            auto_rule_suggestion=suggestion,
        )

    def list_ledger_entries(
        self,
        *,
        ledger_kind: LedgerKind | None = None,
        limit: int = 100,
    ) -> list[LearningLedgerEntry]:
        """List recent ledger entries filtered optionally by kind."""
        return self._repo.list_ledger_entries(ledger_kind=ledger_kind, limit=limit)
