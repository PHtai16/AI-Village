"""Automatic Continuous Experience Capture & Cross-Subsystem Learning Sync (AST-pure)."""

from __future__ import annotations

from datetime import datetime
import logging
from typing import Any, Sequence

from core.contracts.event import Event, sanitize_event_payload
from core.contracts.identifiers import scrub_secret_text
from core.departments.process_models import PatternAnalysisRequest
from core.governance.models import TrustedAuthContext, actor_kind_to_event_source
from core.learning.capabilities import CapabilityRegistryService
from core.learning.models import (
    ExecutionEvidenceMode,
    ExperienceClassification,
    LearningExperienceRecord,
    LearningRepositoryPort,
    utc_now,
)

logger = logging.getLogger(__name__)


class ExperienceCaptureService:
    """Captures structured learning experiences automatically without ever breaking task execution."""

    def __init__(
        self,
        *,
        repo: LearningRepositoryPort,
        journal: Any | None = None,
        process_service: Any | None = None,
        flow_library: Any | None = None,
        knowledge_vault: Any | None = None,
        capability_registry: CapabilityRegistryService | None = None,
        resources_repo: Any | None = None,
        retrospective_repo: Any | None = None,
        artifact_repo: Any | None = None,
        evidence_repo: Any | None = None,
    ) -> None:
        """Initialize ExperienceCaptureService with optional domain service ports."""
        self._repo = repo
        self._journal = journal
        self._process = process_service
        self._flows = flow_library
        self._knowledge = knowledge_vault
        self._capabilities = capability_registry
        self._resources_repo = resources_repo
        self._retro_repo = retrospective_repo
        self._artifact_repo = artifact_repo
        self._evidence_repo = evidence_repo

    def capture_from_task_outcome(
        self,
        *,
        task_id: str,
        run_id: str | None,
        task_title: str,
        task_description: str,
        task_status: str,
        department: str | None = None,
        agent_ids: Sequence[str] = (),
        provider_id: str | None = None,
        model_id: str | None = None,
        qa_status: str | None = None,
        retrospective_id: str | None = None,
        capability_tags: Sequence[str] = (),
        tools_used: Sequence[str] = (),
        skills_invoked: Sequence[str] = (),
        error_code: str | None = None,
        error_message: str | None = None,
        retry_count: int = 0,
        duration_ms: int | None = None,
        campaign_id: str | None = None,
        campaign_task_id: str | None = None,
        execution_evidence_mode: ExecutionEvidenceMode = "single_turn_synthesis",
        auth_context: TrustedAuthContext,
        timestamp: datetime | None = None,
        auto_analyze_threshold: int = 3,
    ) -> LearningExperienceRecord:
        """Distill and persist a deduplicated LearningExperienceRecord from runtime outcome."""
        now = timestamp or utc_now()
        idem_key = f"exp:{task_id}:{run_id or 'none'}:{task_status}"

        # Enrich from persisted retrospective, resource ledger, and evidence when available.
        retro_summary: Any = None
        if retrospective_id and self._retro_repo is not None:
            try:
                stored_retro = self._retro_repo.get_by_retrospective_id(retrospective_id)
                if stored_retro is not None:
                    retro_summary = stored_retro.summary
            except Exception as exc:
                logger.debug("Could not read retrospective '%s' for experience capture: %s", retrospective_id, exc)

        resolved_tools = list(dict.fromkeys(str(t) for t in tools_used if t))
        resolved_skills = list(dict.fromkeys(str(s) for s in skills_invoked if s))
        resolved_agents = list(dict.fromkeys(str(a) for a in agent_ids if a))
        resolved_errors: list[str] = []
        if error_code or error_message:
            sig = f"{error_code or 'ERROR'}: {scrub_secret_text((error_message or '')[:200])}".strip()
            resolved_errors.append(sig)
        resolved_dept = department or "orchestration"
        resolved_duration = duration_ms
        resolved_provider = provider_id
        resolved_model = model_id

        if retro_summary is not None:
            if not resolved_dept or resolved_dept == "orchestration":
                depts = list(getattr(retro_summary, "departments_involved", []) or [])
                if depts:
                    resolved_dept = depts[0]
            if not resolved_agents:
                resolved_agents = list(getattr(retro_summary, "agents_involved", []) or [])
            if not resolved_tools:
                resolved_tools = [
                    str(getattr(t, "tool_id", ""))
                    for t in (getattr(retro_summary, "tools_used", []) or [])
                    if getattr(t, "tool_id", None)
                ]
            if not resolved_skills:
                resolved_skills = [
                    str(s) for s in (getattr(retro_summary, "skills_invoked", []) or []) if s
                ]
            for err in (getattr(retro_summary, "errors_encountered", []) or []):
                ec = getattr(err, "error_code", None) or "ERR"
                msg = getattr(err, "message", None) or ""
                entry = scrub_secret_text(f"{ec}: {msg[:180]}".strip())
                if entry and entry not in resolved_errors:
                    resolved_errors.append(entry)
            if resolved_duration is None:
                resolved_duration = getattr(retro_summary, "duration_ms", None)
            prov_usage = list(getattr(retro_summary, "provider_usage", []) or [])
            if prov_usage:
                resolved_provider = resolved_provider or getattr(prov_usage[0], "provider_id", None)
                resolved_model = resolved_model or getattr(prov_usage[0], "model_id", None)

        total_tokens: int | None = None
        actual_cost: float | None = None
        telemetry_status = "UNAVAILABLE_FROM_PROVIDER"
        if self._resources_repo is not None:
            try:
                from core.departments.resources_models import ResourceLedgerQuery

                entries = self._resources_repo.list_ledger_entries(
                    ResourceLedgerQuery(task_id=task_id)
                )
                if entries:
                    toks = [int(e.total_tokens) for e in entries if e.total_tokens is not None]
                    costs = [float(e.actual_cost_usd) for e in entries if e.actual_cost_usd is not None]
                    if toks:
                        total_tokens = sum(toks)
                        telemetry_status = "VERIFIED_MEASURED"
                    if costs:
                        actual_cost = round(sum(costs), 6)
                    resolved_provider = resolved_provider or entries[0].provider_id
                    resolved_model = resolved_model or entries[0].model_id
            except Exception as exc:
                logger.debug("Resource ledger lookup skipped during experience capture: %s", exc)

        artifact_ids: list[str] = []
        if self._artifact_repo is not None:
            try:
                try:
                    artifacts = self._artifact_repo.list_artifacts(
                        auth_context=auth_context,
                        timestamp=now,
                        task_id=task_id,
                    )
                except TypeError:
                    artifacts = self._artifact_repo.list_artifacts(task_id=task_id)
                artifact_ids = [a.artifact_id for a in artifacts]
            except Exception as exc:
                logger.debug("Artifact listing skipped during experience capture: %s", exc)
                artifact_ids = []

        evidence_ids: list[str] = []
        if self._evidence_repo is not None:
            try:
                try:
                    evidences = self._evidence_repo.list_evidence(
                        auth_context=auth_context,
                        timestamp=now,
                        task_id=task_id,
                    )
                except TypeError:
                    evidences = self._evidence_repo.list_evidence(task_id=task_id)
                evidence_ids = [e.evidence_id for e in evidences]
            except Exception as exc:
                logger.debug("Evidence listing skipped during experience capture: %s", exc)
                evidence_ids = []

        classification = _classify_outcome(
            task_status=task_status,
            qa_status=qa_status or "UNKNOWN",
            retry_count=retry_count,
            errors_count=len(resolved_errors),
            artifacts_count=len(artifact_ids),
            evidence_count=len(evidence_ids),
        )
        resolved_tags = list(dict.fromkeys(str(c) for c in capability_tags if c))
        if not resolved_tags:
            resolved_tags = _infer_capability_tags(resolved_dept, task_title, task_description)

        summary_text = scrub_secret_text(
            f"[{classification}] Task '{task_title[:120]}' ({resolved_dept}) ended '{task_status}' "
            f"with QA '{qa_status or 'UNKNOWN'}' and {len(artifact_ids)} artifact(s)."
        )[:500]
        lessons = _distill_lessons(
            classification=classification,
            task_title=task_title,
            department=resolved_dept,
            skills_invoked=resolved_skills,
            tools_used=resolved_tools,
            errors=resolved_errors,
            qa_status=qa_status or "UNKNOWN",
        )

        record = LearningExperienceRecord(
            idempotency_key=idem_key,
            task_id=task_id,
            run_id=run_id,
            retrospective_id=retrospective_id,
            campaign_id=campaign_id,
            campaign_task_id=campaign_task_id,
            department=resolved_dept,
            agent_ids=resolved_agents,
            provider_id=resolved_provider,
            model_id=resolved_model,
            classification=classification,
            task_status=task_status,
            qa_status=qa_status or "UNKNOWN",
            capability_tags=resolved_tags,
            tools_used=resolved_tools,
            skills_invoked=resolved_skills,
            error_signatures=resolved_errors,
            summary=summary_text,
            lessons=lessons,
            retry_count=max(0, int(retry_count)),
            duration_ms=resolved_duration,
            total_tokens=total_tokens,
            actual_cost_usd=actual_cost,
            telemetry_status=telemetry_status,
            artifact_ids=artifact_ids,
            evidence_ids=evidence_ids,
            execution_evidence_mode=execution_evidence_mode,
            created_at=now,
        )

        saved, created = self._repo.upsert_experience(record)
        if not created:
            return saved

        self._emit_experience_event(saved, auth_context=auth_context, timestamp=now)
        self._sync_downstream_subsystems(
            saved,
            auth_context=auth_context,
            timestamp=now,
            auto_analyze_threshold=auto_analyze_threshold,
        )
        return saved

    def _sync_downstream_subsystems(
        self,
        exp: LearningExperienceRecord,
        *,
        auth_context: TrustedAuthContext,
        timestamp: datetime,
        auto_analyze_threshold: int,
    ) -> None:
        # 1. Update Capability Registry stats non-destructively.
        if self._capabilities is not None:
            succeeded = exp.classification in {"SUCCESSFUL", "RECOVERED"}
            verified = exp.qa_status in {"VERIFIED_PASS", "PASSED", "QA_PASS", "DIRECT_ANSWER"}
            for cap_id in exp.capability_tags:
                try:
                    self._capabilities.record_practice_outcome(
                        capability_id=cap_id,
                        succeeded=succeeded,
                        verified=verified,
                        skill_id=exp.skills_invoked[0] if exp.skills_invoked else None,
                        evidence_summary=exp.summary,
                        timestamp=timestamp,
                    )
                except Exception as exc:
                    logger.warning("Failed updating capability '%s' from experience: %s", cap_id, exc)

        # 2. Record repeated or blocking failure signatures into Technical Error Ledger.
        if self._flows is not None and exp.error_signatures and exp.classification in {"FAILED", "RECOVERED", "PARTIAL"}:
            try:
                err_tag = exp.error_signatures[0].split(":")[0].strip()[:80] or "RUNTIME_ERROR"
                self._flows.record_technical_error(
                    error_tag=err_tag,
                    where_failed=f"dept:{exp.department}",
                    root_cause=exp.error_signatures[0][:500],
                    fix_applied="Recorded automatically for regression prevention."
                    if exp.classification == "RECOVERED"
                    else "Requires inspection or new Skill procedure.",
                    prevention_rule=exp.lessons[0] if exp.lessons else "Verify inputs and acceptance criteria before finish.",
                    actor_id=auth_context.actor_id,
                    task_id=exp.task_id,
                    role_or_skill=(exp.skills_invoked[0] if exp.skills_invoked else exp.department),
                    now=timestamp,
                )
            except Exception as exc:
                logger.warning("Failed recording technical ledger entry for '%s': %s", exp.task_id, exc)

        # 3. Record reusable KnowledgeEntry for verified/recovered tasks.
        if (
            self._knowledge is not None
            and auth_context.actor_kind in {"master_agent", "human_operator"}
            and exp.classification in {"SUCCESSFUL", "RECOVERED"}
            and exp.lessons
        ):
            try:
                dept_arg = exp.department if exp.department != "orchestration" else None
                md = "\n".join(f"- {ln}" for ln in exp.lessons)
                self._knowledge.record_knowledge(
                    auth_context=auth_context,
                    title=f"Exp: {exp.department} ({exp.task_id})"[:190],
                    category="playbook" if exp.skills_invoked else "deliverable_summary",
                    content_markdown=f"{exp.summary}\n\n{md}",
                    timestamp=timestamp,
                    access_scope="global",
                    department=dept_arg,
                    task_id=exp.task_id,
                    source_artifact_id=exp.artifact_ids[0] if exp.artifact_ids else None,
                    source_evidence_id=exp.evidence_ids[0] if exp.evidence_ids else None,
                    tags=list(dict.fromkeys([exp.department, *exp.capability_tags]))[:10],
                    metadata={"experience_id": exp.experience_id, "classification": exp.classification},
                )
            except Exception as exc:
                logger.warning("Failed auto-indexing knowledge for '%s': %s", exp.task_id, exc)

        # 4. Trigger Process pattern analysis automatically once sufficient retrospectives accumulate.
        if (
            self._process is not None
            and self._retro_repo is not None
            and auth_context.actor_kind in {"master_agent", "human_operator"}
        ):
            try:
                retro_count = len(self._retro_repo.list_retrospectives(limit=max(10, auto_analyze_threshold)))
                if retro_count >= max(2, auto_analyze_threshold):
                    self._process.analyze_patterns_and_suggest_improvements(
                        PatternAnalysisRequest(
                            min_occurrences=max(2, auto_analyze_threshold),
                            timestamp=timestamp,
                        ),
                        auth_context=auth_context,
                    )
            except Exception as exc:
                logger.warning("Auto pattern analysis deferred for task '%s': %s", exp.task_id, exc)

    def _emit_experience_event(
        self,
        exp: LearningExperienceRecord,
        *,
        auth_context: TrustedAuthContext,
        timestamp: datetime,
    ) -> None:
        if self._journal is None:
            return
        try:
            self._journal.append(
                Event(
                    timestamp=timestamp,
                    event_type="learning.experience_recorded",
                    source=actor_kind_to_event_source(auth_context.actor_kind),
                    task_id=exp.task_id,
                    run_id=exp.run_id,
                    actor_id=auth_context.actor_id,
                    provider_id=exp.provider_id,
                    redacted_payload=sanitize_event_payload(
                        {
                            "experience_id": exp.experience_id,
                            "classification": exp.classification,
                            "department": exp.department,
                            "capability_tags": exp.capability_tags,
                            "skills_invoked": exp.skills_invoked,
                        }
                    ),
                )
            )
        except Exception as exc:
            logger.warning("Failed emitting learning.experience_recorded: %s", exc)


def _classify_outcome(
    *,
    task_status: str,
    qa_status: str,
    retry_count: int,
    errors_count: int,
    artifacts_count: int,
    evidence_count: int,
) -> ExperienceClassification:
    status_u = task_status.upper()
    qa_u = qa_status.upper()
    if status_u == "COMPLETED":
        if retry_count > 0 or errors_count > 0:
            return "RECOVERED"
        if qa_u in {"VERIFIED_PASS", "PASSED", "QA_PASS", "DIRECT_ANSWER"} or evidence_count > 0:
            return "SUCCESSFUL"
        if artifacts_count > 0:
            return "UNVERIFIED"
        return "SUCCESSFUL"
    if status_u in {"FAILED", "CANCELLED", "BLOCKED", "TIMED_OUT"}:
        if artifacts_count > 0 or evidence_count > 0:
            return "PARTIAL"
        return "FAILED"
    return "PARTIAL"


def _infer_capability_tags(department: str, title: str, description: str) -> list[str]:
    text = f"{title} {description}".lower()
    dept = department.lower()
    tags: list[str] = []
    keyword_map = (
        ("pytest", "it_python_pytest_authoring"),
        ("python", "it_python_pytest_authoring"),
        ("debug", "it_debugging_root_cause"),
        ("sqlite", "it_sqlite_schema_query"),
        ("docx", "service_docx_report_delivery"),
        ("xlsx", "service_xlsx_spreadsheet_analysis"),
        ("pptx", "service_pptx_presentation_build"),
        ("research", "research_source_synthesis"),
        ("nghiên cứu", "research_source_synthesis"),
        ("skill", "process_skill_authoring"),
        ("quota", "resources_usage_audit"),
        ("token", "resources_usage_audit"),
        ("qa", "qa_independent_verification"),
        ("kiểm", "qa_independent_verification"),
    )
    for kw, cap_id in keyword_map:
        if kw in text and cap_id not in tags:
            tags.append(cap_id)
    if not tags:
        dept_defaults = {
            "reception": "reception_brief_triage",
            "marketing": "research_source_synthesis",
            "service": "service_docx_report_delivery",
            "it": "it_python_pytest_authoring",
            "qa": "qa_independent_verification",
            "process": "process_workflow_retrospective",
            "resources": "resources_usage_audit",
            "hr": "hr_capability_gap_analysis",
            "vault": "vault_knowledge_structuring",
        }
        tags.append(dept_defaults.get(dept, "file_workspace_handling"))
    return tags[:4]


def _distill_lessons(
    *,
    classification: ExperienceClassification,
    task_title: str,
    department: str,
    skills_invoked: Sequence[str],
    tools_used: Sequence[str],
    errors: Sequence[str],
    qa_status: str,
) -> list[str]:
    lessons: list[str] = []
    if classification == "SUCCESSFUL":
        skill_note = f" using skill(s) {', '.join(skills_invoked)}" if skills_invoked else ""
        tool_note = f" with tools {', '.join(tools_used[:4])}" if tools_used else ""
        lessons.append(
            f"Completed '{task_title[:80]}' in {department}{skill_note}{tool_note} (QA={qa_status})."
        )
    elif classification == "RECOVERED":
        lessons.append(
            f"Recovered '{task_title[:80]}' after {errors[0][:140] if errors else 'retry'}; verify preconditions early."
        )
    elif classification == "UNVERIFIED":
        lessons.append(
            f"Outputs produced for '{task_title[:80]}' lacked independent QA verification evidence."
        )
    else:
        lessons.append(
            f"Task '{task_title[:80]}' in {department} stalled ({errors[0][:140] if errors else 'no details'}); simplify step scope or supply fixture."
        )
    return lessons
