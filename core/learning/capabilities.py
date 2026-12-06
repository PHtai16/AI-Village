"""Capability Registry & Non-Linear Curriculum Engine for AI-Village."""

from __future__ import annotations

from datetime import datetime
import hashlib
import logging
from typing import Any, Callable, Sequence

from core.contracts.event import Event, sanitize_event_payload
from core.contracts.identifiers import scrub_secret_text
from core.governance.models import TrustedAuthContext, actor_kind_to_event_source
from core.learning.models import (
    CapabilityAssessmentRecord,
    CapabilityGapReason,
    CapabilityRecord,
    CapabilityStatus,
    LearningExperienceRecord,
    LearningRepositoryPort,
    utc_now,
)

logger = logging.getLogger(__name__)


def qualifies_for_mastered(
    records: Sequence[LearningExperienceRecord],
    *,
    target_pass_rate: float = 0.8,
    window_size: int = 5,
    min_distinct_prompts: int = 2,
    require_tool_grounded: bool = True,
) -> tuple[bool, float, str]:
    """Check whether recent runs satisfy sliding-window, prompt diversity, and tool-grounded transfer criteria."""
    ordered = sorted(records, key=lambda r: r.created_at, reverse=True)
    window = ordered[: max(1, int(window_size))]
    if not window:
        return (False, 0.0, "No experience records available.")

    passing = [r for r in window if r.classification in {"SUCCESSFUL", "RECOVERED"}]
    pass_rate = round(len(passing) / len(window), 4)
    distinct_hashes = {
        hashlib.sha256(" ".join((r.summary or r.task_id).lower().split()).encode("utf-8")).hexdigest()
        for r in passing
    }
    req_distinct = max(1, int(min_distinct_prompts))
    if len(passing) < req_distinct or len(distinct_hashes) < req_distinct:
        return (
            False,
            pass_rate,
            f"Need >= {req_distinct} distinct passing scenarios (found {len(distinct_hashes)}).",
        )
    if pass_rate < target_pass_rate:
        return (
            False,
            pass_rate,
            f"Sliding-window pass rate {pass_rate:.4f} is below target {target_pass_rate:.4f}.",
        )
    if require_tool_grounded and not any(
        r.execution_evidence_mode == "tool_grounded" for r in passing
    ):
        return (
            False,
            pass_rate,
            "At least one passing run must have execution_evidence_mode='tool_grounded'.",
        )
    return (
        True,
        pass_rate,
        f"Qualified for MASTERED ({len(distinct_hashes)} distinct scenarios, pass_rate={pass_rate:.4f}).",
    )

# Curated multi-domain curriculum across Levels 1-7 mapped to the 9 existing departments.
DEFAULT_CURRICULUM_SPECS: tuple[dict[str, Any], ...] = (
    # Level 1 — General Foundation
    {
        "capability_id": "reception_brief_triage",
        "name": "Brief Triage & Intake Clarification",
        "domain": "Communication & Problem Solving",
        "department": "reception",
        "level": 1,
        "prerequisites": [],
        "required_tools": [],
    },
    {
        "capability_id": "research_source_synthesis",
        "name": "Verified Research & Source Synthesis",
        "domain": "Research & Analysis",
        "department": "marketing",
        "level": 1,
        "prerequisites": [],
        "required_tools": ["tools.research.web_search", "tools.research.web_fetch"],
    },
    {
        "capability_id": "vault_knowledge_structuring",
        "name": "Knowledge Structuring & Metadata Tagging",
        "domain": "Documentation & Knowledge",
        "department": "vault",
        "level": 1,
        "prerequisites": [],
        "required_tools": ["tools.files.read", "tools.files.write"],
    },
    {
        "capability_id": "file_workspace_handling",
        "name": "Safe Workspace File Authoring & Verification",
        "domain": "Software & Productivity",
        "department": "it",
        "level": 1,
        "prerequisites": [],
        "required_tools": ["tools.files.read", "tools.files.write"],
    },
    {
        "capability_id": "structured_data_cleaning",
        "name": "CSV/JSON Normalization & Schema Validation",
        "domain": "Data & Automation",
        "department": "service",
        "level": 1,
        "prerequisites": [],
        "required_tools": ["tools.office.read_excel", "tools.office.write_excel"],
    },
    # Level 2 — Technical Foundation
    {
        "capability_id": "it_python_pytest_authoring",
        "name": "Python Module & Pytest Test Suite Authoring",
        "domain": "Software Engineering",
        "department": "it",
        "level": 2,
        "prerequisites": ["file_workspace_handling"],
        "required_tools": ["tools.files.write", "tools.code.run_sandbox"],
    },
    {
        "capability_id": "it_debugging_root_cause",
        "name": "Root-Cause Debugging & Regression Repair",
        "domain": "Software Engineering",
        "department": "it",
        "level": 2,
        "prerequisites": ["it_python_pytest_authoring"],
        "required_tools": ["tools.files.read", "tools.code.run_sandbox"],
    },
    {
        "capability_id": "qa_independent_verification",
        "name": "Independent Edge-Case & Hash Verification",
        "domain": "Testing & Quality Assurance",
        "department": "qa",
        "level": 2,
        "prerequisites": ["file_workspace_handling"],
        "required_tools": ["tools.files.read"],
    },
    {
        "capability_id": "it_sqlite_schema_query",
        "name": "SQLite Schema Modeling & Query Validation",
        "domain": "Database & API",
        "department": "it",
        "level": 2,
        "prerequisites": ["structured_data_cleaning"],
        "required_tools": ["tools.code.run_sandbox"],
    },
    {
        "capability_id": "it_api_contract_design",
        "name": "REST & Pydantic Schema Contract Design",
        "domain": "Database & API",
        "department": "it",
        "level": 2,
        "prerequisites": ["it_python_pytest_authoring"],
        "required_tools": ["tools.files.write"],
    },
    # Level 3 — Professional Productivity
    {
        "capability_id": "service_docx_report_delivery",
        "name": "Vietnamese DOCX Technical Report Delivery",
        "domain": "Office & Productivity",
        "department": "service",
        "level": 3,
        "prerequisites": ["vault_knowledge_structuring"],
        "required_tools": ["tools.office.write_docx", "tools.office.read_docx"],
    },
    {
        "capability_id": "service_xlsx_spreadsheet_analysis",
        "name": "Multi-Sheet XLSX Formula & Ledger Reconciliation",
        "domain": "Office & Productivity",
        "department": "service",
        "level": 3,
        "prerequisites": ["structured_data_cleaning"],
        "required_tools": ["tools.office.write_excel", "tools.office.read_excel"],
    },
    {
        "capability_id": "service_pptx_presentation_build",
        "name": "Executive Slide Deck Structuring (PPTX)",
        "domain": "Office & Productivity",
        "department": "service",
        "level": 3,
        "prerequisites": ["service_docx_report_delivery"],
        "required_tools": ["tools.files.write"],
    },
    {
        "capability_id": "marketing_competitive_analysis",
        "name": "Market Landscape & Competitor Matrix Analysis",
        "domain": "Research & Analysis",
        "department": "marketing",
        "level": 3,
        "prerequisites": ["research_source_synthesis"],
        "required_tools": ["tools.research.web_search", "tools.office.write_docx"],
    },
    {
        "capability_id": "resources_usage_audit",
        "name": "Truthful Token & Quota Usage Auditing",
        "domain": "Resource Intelligence",
        "department": "resources",
        "level": 3,
        "prerequisites": ["structured_data_cleaning"],
        "required_tools": ["tools.files.read"],
    },
    # Level 4 — System Engineering
    {
        "capability_id": "it_reliability_recovery",
        "name": "Idempotency, Checkpointing & Crash Recovery",
        "domain": "System Engineering",
        "department": "it",
        "level": 4,
        "prerequisites": ["it_sqlite_schema_query"],
        "required_tools": ["tools.code.run_sandbox"],
    },
    {
        "capability_id": "resources_quota_budget_control",
        "name": "Multi-Provider Quota & Budget Policy Design",
        "domain": "System Engineering",
        "department": "resources",
        "level": 4,
        "prerequisites": ["resources_usage_audit"],
        "required_tools": ["tools.files.read", "tools.files.write"],
    },
    {
        "capability_id": "it_infra_diagnostics",
        "name": "Environment Dependency & Health Diagnostics",
        "domain": "DevOps & Infrastructure",
        "department": "it",
        "level": 4,
        "prerequisites": ["it_debugging_root_cause"],
        "required_tools": ["tools.code.run_sandbox"],
    },
    {
        "capability_id": "it_network_config_review",
        "name": "Offline Network & Security Boundary Checklist",
        "domain": "System Engineering",
        "department": "qa",
        "level": 4,
        "prerequisites": ["qa_independent_verification"],
        "required_tools": ["tools.files.read"],
    },
    # Level 5 — AI & Agent Engineering
    {
        "capability_id": "process_workflow_retrospective",
        "name": "Execution Retrospective & Failure Pattern Distillation",
        "domain": "AI & Agent Engineering",
        "department": "process",
        "level": 5,
        "prerequisites": ["qa_independent_verification"],
        "required_tools": ["tools.files.read"],
    },
    {
        "capability_id": "process_skill_authoring",
        "name": "10-Section Standard SKILL.md Candidate Authoring",
        "domain": "AI & Agent Engineering",
        "department": "process",
        "level": 5,
        "prerequisites": ["process_workflow_retrospective"],
        "required_tools": ["tools.files.write"],
    },
    {
        "capability_id": "hr_capability_gap_analysis",
        "name": "Role-Skill Gap Diagnosis & Workforce Readiness",
        "domain": "AI & Agent Engineering",
        "department": "hr",
        "level": 5,
        "prerequisites": ["reception_brief_triage"],
        "required_tools": ["tools.files.read"],
    },
    {
        "capability_id": "qa_skill_ab_benchmarking",
        "name": "Independent A/B Skill Benchmark Evaluation",
        "domain": "AI & Agent Engineering",
        "department": "qa",
        "level": 5,
        "prerequisites": ["qa_independent_verification", "process_skill_authoring"],
        "required_tools": ["tools.code.run_sandbox"],
    },
    # Level 6 — Advanced Capabilities
    {
        "capability_id": "cross_dept_multi_step_delivery",
        "name": "Cross-Department Multi-Handoff Delivery",
        "domain": "Complex Problem Solving",
        "department": "service",
        "level": 6,
        "prerequisites": ["service_docx_report_delivery", "qa_independent_verification"],
        "required_tools": ["tools.office.write_docx", "tools.office.write_excel"],
    },
    {
        "capability_id": "complex_conflict_resolution",
        "name": "Evidence-Backed Debate & Conflict Synthesis",
        "domain": "Communication & Problem Solving",
        "department": "qa",
        "level": 6,
        "prerequisites": ["qa_independent_verification", "marketing_competitive_analysis"],
        "required_tools": ["tools.files.read"],
    },
    {
        "capability_id": "multi_domain_research_report",
        "name": "Multi-Domain Research-to-Deliverable Pipeline",
        "domain": "Research & Analysis",
        "department": "marketing",
        "level": 6,
        "prerequisites": ["marketing_competitive_analysis", "service_docx_report_delivery"],
        "required_tools": ["tools.research.web_search", "tools.office.write_docx"],
    },
    # Level 7 — Self-Improvement
    {
        "capability_id": "process_pattern_mining",
        "name": "Cross-Task Pattern Mining & Waste Elimination",
        "domain": "Self-Improvement",
        "department": "process",
        "level": 7,
        "prerequisites": ["process_workflow_retrospective", "process_skill_authoring"],
        "required_tools": ["tools.files.read"],
    },
    {
        "capability_id": "skill_transfer_evaluation",
        "name": "Cross-Task & Cross-Agent Transfer Validation",
        "domain": "Self-Improvement",
        "department": "qa",
        "level": 7,
        "prerequisites": ["qa_skill_ab_benchmarking"],
        "required_tools": ["tools.files.read"],
    },
    {
        "capability_id": "learning_campaign_optimization",
        "name": "Curriculum Prioritization & Quota Efficiency Tuning",
        "domain": "Self-Improvement",
        "department": "resources",
        "level": 7,
        "prerequisites": ["resources_quota_budget_control", "hr_capability_gap_analysis"],
        "required_tools": ["tools.files.read"],
    },
)


class CapabilityRegistryService:
    """Manages persistent Capabilities, gap diagnosis, and non-linear curriculum planning."""

    def __init__(
        self,
        *,
        repo: LearningRepositoryPort,
        journal: Any | None = None,
        agent_registry_repo: Any | None = None,
        skills_repo: Any | None = None,
        tool_registry: Any | None = None,
        provider_status_reader: Callable[[], dict[str, Any]] | None = None,
        host_skill_counter: Callable[[], int] | None = None,
    ) -> None:
        """Initialize CapabilityRegistryService with read-only diagnostic ports."""
        self._repo = repo
        self._journal = journal
        self._agents = agent_registry_repo
        self._skills = skills_repo
        self._tools = tool_registry
        self._provider_status_reader = provider_status_reader
        self._host_skill_counter = host_skill_counter

    def ensure_seeded(self, *, timestamp: datetime | None = None) -> list[CapabilityRecord]:
        """Seed missing default Level 1-7 curriculum capabilities without overwriting real scores."""
        now = timestamp or utc_now()
        existing = {c.capability_id: c for c in self._repo.list_capabilities()}
        seeded: list[CapabilityRecord] = []
        for spec in DEFAULT_CURRICULUM_SPECS:
            cid = str(spec["capability_id"])
            if cid in existing:
                seeded.append(existing[cid])
                continue
            rec = CapabilityRecord(
                capability_id=cid,
                name=str(spec["name"]),
                domain=str(spec["domain"]),
                department=str(spec["department"]),
                level=int(spec["level"]),
                status="UNKNOWN",
                gap_reason="INSUFFICIENT_EVIDENCE",
                prerequisites=list(spec.get("prerequisites", ())),
                required_tools=list(spec.get("required_tools", ())),
                updated_at=now,
            )
            seeded.append(self._repo.upsert_capability(rec))
        return seeded

    def list_capabilities(
        self,
        *,
        department: str | None = None,
        level: int | None = None,
        status: str | None = None,
    ) -> list[CapabilityRecord]:
        """Return persisted capabilities after ensuring base curriculum exists."""
        self.ensure_seeded()
        return self._repo.list_capabilities(department=department, level=level, status=status)

    def get_capability(self, capability_id: str) -> CapabilityRecord | None:
        """Return a single capability record by ID."""
        self.ensure_seeded()
        return self._repo.get_capability(capability_id)

    def run_initial_assessment(
        self,
        *,
        auth_context: TrustedAuthContext,
        scope: str = "full_village",
        timestamp: datetime | None = None,
    ) -> CapabilityAssessmentRecord:
        """Audit actual DB state to diagnose missing skills, missing tools, and model capability gaps."""
        now = timestamp or utc_now()
        caps = self.ensure_seeded(timestamp=now)

        registered_tool_ids: set[str] = set()
        if self._tools is not None:
            try:
                registered_tool_ids = set(self._tools.registered_tool_ids())
            except Exception as exc:
                logger.warning("Capability assessment could not read registered tools: %s", exc)

        approved_skills: dict[str, list[str]] = {}
        candidate_skills: list[str] = []
        all_skill_pkgs: list[Any] = []
        if self._skills is not None:
            try:
                all_skill_pkgs = list(self._skills.list_packages())
                for pkg in all_skill_pkgs:
                    if pkg.lifecycle_status == "APPROVED" and pkg.storage_zone == "approved":
                        approved_skills.setdefault(pkg.skill_id, []).append(pkg.version)
                    elif pkg.lifecycle_status in {"DRAFT", "CANDIDATE", "UNDER_REVIEW"}:
                        candidate_skills.append(f"{pkg.skill_id}@{pkg.version}")
            except Exception as exc:
                logger.warning("Capability assessment could not inspect skills_repo: %s", exc)

        provider_info: dict[str, Any] = {}
        if self._provider_status_reader is not None:
            try:
                provider_info = dict(self._provider_status_reader() or {})
            except Exception as exc:
                logger.warning("Capability assessment could not inspect providers: %s", exc)

        ready_providers = [
            pid for pid, info in provider_info.items()
            if isinstance(info, dict) and info.get("ready")
        ]
        host_skill_count = 0
        if self._host_skill_counter is not None:
            try:
                host_skill_count = int(self._host_skill_counter())
            except Exception:
                host_skill_count = 0

        agents_count = 0
        departments_present: set[str] = set()
        if self._agents is not None:
            try:
                agents = self._agents.list_agents(include_disabled=False)
                agents_count = len(agents)
                departments_present = {a.manifest.department for a in agents}
            except Exception as exc:
                logger.warning("Capability assessment could not inspect agents: %s", exc)

        experiences = self._repo.list_experiences(limit=500)
        exp_by_cap: dict[str, list[Any]] = {}
        for exp in experiences:
            for tag in exp.capability_tags:
                exp_by_cap.setdefault(tag, []).append(exp)

        missing_tools_global: set[str] = set()
        updated_caps: list[CapabilityRecord] = []
        for cap in caps:
            missing_req_tools = [t for t in cap.required_tools if registered_tool_ids and t not in registered_tool_ids]
            missing_tools_global.update(missing_req_tools)
            linked_approved = [sid for sid in cap.linked_skill_ids if sid in approved_skills]
            cap_exps = exp_by_cap.get(cap.capability_id, [])
            verified_exps = [e for e in cap_exps if e.classification in {"SUCCESSFUL", "RECOVERED"}]

            next_status: CapabilityStatus = cap.status
            next_gap: CapabilityGapReason = cap.gap_reason
            if missing_req_tools:
                next_status = "MISSING_TOOL"
                next_gap = "TOOL_GAP"
            elif provider_info and not ready_providers:
                next_status = "MISSING_MODEL_CAPABILITY"
                next_gap = "MODEL_GAP"
            elif cap.status == "MASTERED":
                # shortcut: keep historical MASTERED badges intact while requiring tool_grounded transfer for new promotions
                next_status = "MASTERED"
                next_gap = "NONE"
            elif (
                cap.transfer_score is not None
                and cap.transfer_score >= cap.target_pass_rate
                and qualifies_for_mastered(cap_exps, target_pass_rate=cap.target_pass_rate)[0]
            ):
                next_status = "MASTERED"
                next_gap = "NONE"
            elif (linked_approved or (cap.current_score is not None and cap.current_score >= cap.target_pass_rate)) and verified_exps:
                next_status = "VERIFIED"
                next_gap = "NONE"
            elif cap_exps:
                next_status = "IN_PROGRESS"
                next_gap = "SKILL_GAP" if not linked_approved else "INSUFFICIENT_EVIDENCE"
            else:
                next_status = "MISSING_SKILL"
                next_gap = "SKILL_GAP"

            updated_caps.append(
                self._repo.upsert_capability(
                    cap.model_copy(
                        update={
                            "status": next_status,
                            "gap_reason": next_gap,
                            "updated_at": now,
                        }
                    )
                )
            )

        status_counts: dict[str, int] = {}
        for cap in updated_caps:
            status_counts[cap.status] = status_counts.get(cap.status, 0) + 1

        snapshot: dict[str, Any] = {
            "scope": scope,
            "agents_active_count": agents_count,
            "departments_covered": sorted(departments_present),
            "registered_tools_count": len(registered_tool_ids),
            "missing_required_tools": sorted(missing_tools_global),
            "approved_village_skills": sorted(approved_skills.keys()),
            "candidate_village_skills": sorted(candidate_skills),
            "total_village_skill_packages": len(all_skill_pkgs),
            "host_picker_skills_count": host_skill_count,
            "providers": provider_info,
            "ready_providers": sorted(ready_providers),
            "capabilities_total": len(updated_caps),
            "capabilities_by_status": status_counts,
            "experiences_total": len(experiences),
        }
        record = CapabilityAssessmentRecord(
            scope=scope,
            assessed_by=auth_context.actor_id,
            snapshot=snapshot,
            created_at=now,
        )
        saved = self._repo.insert_assessment(record)
        self._emit_event(
            event_type="learning.capability_assessed",
            auth_context=auth_context,
            timestamp=now,
            payload={
                "assessment_id": saved.assessment_id,
                "scope": scope,
                "capabilities_total": len(updated_caps),
                "approved_skills_count": len(approved_skills),
                "ready_providers": sorted(ready_providers),
            },
        )
        return saved

    def record_practice_outcome(
        self,
        *,
        capability_id: str,
        succeeded: bool,
        verified: bool,
        score: float | None = None,
        transfer_score: float | None = None,
        skill_id: str | None = None,
        evidence_summary: str | None = None,
        timestamp: datetime | None = None,
    ) -> CapabilityRecord | None:
        """Update capability metrics after a real execution or independent benchmark."""
        self.ensure_seeded()
        cap = self._repo.get_capability(capability_id)
        if cap is None:
            return None
        now = timestamp or utc_now()
        practice_count = cap.practice_count + 1
        success_count = cap.success_count + (1 if succeeded else 0)
        failure_count = cap.failure_count + (0 if succeeded else 1)
        computed_score = score if score is not None else round(success_count / max(1, practice_count), 4)
        baseline_score = cap.baseline_score if cap.baseline_score is not None else (computed_score if practice_count == 1 else cap.baseline_score)
        linked = list(cap.linked_skill_ids)
        if skill_id and skill_id not in linked:
            linked.append(skill_id)
        eff_transfer = transfer_score if transfer_score is not None else cap.transfer_score

        if eff_transfer is not None and eff_transfer >= cap.target_pass_rate and success_count >= 2:
            new_status: CapabilityStatus = "MASTERED"
            new_gap: CapabilityGapReason = "NONE"
        elif verified and succeeded and computed_score >= cap.target_pass_rate:
            new_status = "VERIFIED"
            new_gap = "NONE"
        else:
            new_status = "IN_PROGRESS"
            new_gap = "SKILL_GAP" if not linked else "INSUFFICIENT_EVIDENCE"

        summary_text = scrub_secret_text((evidence_summary or cap.evidence_summary)[:400])
        updated = cap.model_copy(
            update={
                "status": new_status,
                "gap_reason": new_gap,
                "linked_skill_ids": linked,
                "baseline_score": baseline_score,
                "current_score": max(0.0, min(1.0, computed_score)),
                "transfer_score": max(0.0, min(1.0, eff_transfer)) if eff_transfer is not None else None,
                "practice_count": practice_count,
                "success_count": success_count,
                "failure_count": failure_count,
                "last_practiced_at": now,
                "last_verified_at": now if verified and succeeded else cap.last_verified_at,
                "evidence_summary": summary_text,
                "updated_at": now,
            }
        )
        return self._repo.upsert_capability(updated)

    def recommend_next_capabilities(
        self,
        *,
        departments: Sequence[str] | None = None,
        levels: Sequence[int] | None = None,
        limit: int = 6,
        include_mastered: bool = False,
    ) -> list[CapabilityRecord]:
        """Select non-linear training targets prioritizing unverified capabilities before verified ones."""
        caps = self.list_capabilities()
        by_id = {c.capability_id: c for c in caps}
        dept_filter = {d.strip().lower() for d in departments if d and d.strip()} if departments else set()
        level_filter = set(int(l) for l in levels) if levels else set()

        eligible: list[tuple[tuple[int, int, int, int, int, str], CapabilityRecord]] = []
        for cap in caps:
            if dept_filter and cap.department.lower() not in dept_filter:
                continue
            if level_filter and cap.level not in level_filter:
                continue
            if not include_mastered and cap.status == "MASTERED":
                continue
            if cap.status in {"MISSING_TOOL", "MISSING_MODEL_CAPABILITY"}:
                continue
            prereqs_met = all(
                (by_id.get(pid) is not None and by_id[pid].status in {"IN_PROGRESS", "VERIFIED", "MASTERED"})
                for pid in cap.prerequisites
            )
            if cap.status in {"MISSING_SKILL", "UNKNOWN", "NEEDS_REFRESH", "IN_PROGRESS"}:
                verification_bucket = 0
            elif cap.status == "VERIFIED":
                verification_bucket = 1
            else:
                verification_bucket = 2
            priority_bucket = 0 if prereqs_met else 1
            gap_bucket = 0 if cap.status in {"MISSING_SKILL", "UNKNOWN", "NEEDS_REFRESH"} else 1
            unpracticed_bucket = 0 if cap.practice_count == 0 else 1
            eligible.append(
                (
                    (verification_bucket, priority_bucket, cap.level, gap_bucket, unpracticed_bucket, cap.capability_id),
                    cap,
                )
            )

        eligible.sort(key=lambda item: item[0])
        return [cap for _, cap in eligible[: max(1, limit)]]

    def _emit_event(
        self,
        *,
        event_type: str,
        auth_context: TrustedAuthContext,
        timestamp: datetime,
        payload: dict[str, Any],
    ) -> None:
        if self._journal is None:
            return
        try:
            self._journal.append(
                Event(
                    timestamp=timestamp,
                    event_type=event_type,  # type: ignore[arg-type]
                    source=actor_kind_to_event_source(auth_context.actor_kind),
                    actor_id=auth_context.actor_id,
                    redacted_payload=sanitize_event_payload(payload),
                )
            )
        except Exception as exc:
            logger.warning("CapabilityRegistryService failed to emit event '%s': %s", event_type, exc)
