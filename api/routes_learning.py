"""Phase 16.5 FastAPI HTTP routes for Continuous Learning, Capability Registry, Campaigns, Skills, and Budgets."""

from __future__ import annotations

from datetime import datetime, timezone
import logging
import re
from typing import Any, Callable

from fastapi import APIRouter, HTTPException, Query, Request

from api.auth import get_command_service, get_read_service, map_domain_exception
from core.departments.process_models import PatternAnalysisRequest
from core.departments.resources_models import RegisterBudgetPolicyRequest
from core.governance.models import TrustedAuthContext
from core.learning.campaigns import CampaignTaskExecutionOutcome
from core.learning.models import (
    CampaignLimits,
    LearningCampaignRecord,
    LearningCampaignTaskRecord,
    LearningOverviewDTO,
)
from core.learning.task_generator import get_collaboration_scenario
from core.runtime.application_services import SubmitTaskCommand
from core.runtime.pipeline import PipelineExecutionRequest, PipelineStepInput
from core.skills.models import ActivateSkillRequest, RollbackSkillRequest
from storage.knowledge.models import KnowledgeSearchQuery

logger = logging.getLogger(__name__)

_DEPARTMENT_AGENT_MAP: dict[str, str] = {
    "hr": "hr.talent_specialist",
    "it": "it.artifact_worker",
    "marketing": "marketing.research_writer",
    "process": "process.workflow_auditor",
    "qa": "qa.verification_auditor",
    "reception": "reception.intake_clerk",
    "resources": "resources.ledger_analyst",
    "service": "service.delivery_coordinator",
    "vault": "vault.archive_curator",
}

_COLLAB_DEPARTMENT_AGENT_MAP: dict[str, str] = {
    "hr": "hr.role_architect",
    "it": "it.backend_architect",
    "marketing": "marketing.data_analyst",
    "process": "process.retrospective_coach",
    "qa": "qa.security_auditor",
    "reception": "reception.intake_analyst",
    "resources": "resources.quota_controller",
    "service": "service.doc_intelligence",
    "vault": "vault.knowledge_curator",
}


_CURATED_KNOWLEDGE_CATEGORIES: frozenset[str] = frozenset(
    {"standard", "research_finding", "architecture", "playbook"}
)
_TOPIC_STOPWORDS: frozenset[str] = frozenset(
    {"the", "and", "for", "with", "from", "into", "practice", "research", "academic", "step", "test", "learning"}
)


def _rank_knowledge_hit(hit: Any, topic_tokens: set[str]) -> tuple[int, int, int, float, str]:
    """Rank curated academic/standard Vault briefs and topic-matched entries ahead of generic logs."""
    entry = getattr(hit, "entry", hit)
    category = str(getattr(entry, "category", "") or "").strip().lower()
    title = str(getattr(entry, "title", "") or "").strip()
    tags = " ".join(str(t) for t in (getattr(entry, "tags", None) or []))
    body = str(getattr(entry, "content_markdown", "") or "")
    meta = getattr(entry, "metadata", None)
    sources = meta.get("sources") if isinstance(meta, dict) else None
    updated_at = getattr(entry, "updated_at", None)

    is_curated = category in _CURATED_KNOWLEDGE_CATEGORIES and not title.lower().startswith("exp:")
    curated_bucket = 0 if is_curated else 1
    haystack = f"{title} {tags} {body[:400]}".lower()
    topic_overlap = sum(1 for tok in topic_tokens if tok in haystack)
    has_sources = 1 if sources else 0
    updated_ts = float(updated_at.timestamp()) if hasattr(updated_at, "timestamp") else 0.0
    kid = str(getattr(entry, "knowledge_id", "") or "")
    return (curated_bucket, -topic_overlap, -has_sources, -updated_ts, kid)


def _build_department_knowledge_context(
    c: Any,
    department: str,
    auth: TrustedAuthContext,
    *,
    max_chars: int = 1800,
    limit: int = 2,
    topic_hint: str = "",
) -> str:
    """Fetch top curated academic/standard Vault entries for a department as prompt grounding."""
    vault = getattr(c, "evidence_vault", None)
    if vault is None:
        return ""
    now = datetime.now(timezone.utc)
    try:
        res = vault.search_knowledge(
            KnowledgeSearchQuery(query_text="", department=department, approval_status="APPROVED", limit=50),
            auth_context=auth,
            timestamp=now,
        )
        hits = list(getattr(res, "hits", []) or [])
        if not hits:
            res = vault.search_knowledge(
                KnowledgeSearchQuery(query_text="", department=department, limit=50),
                auth_context=auth,
                timestamp=now,
            )
            hits = list(getattr(res, "hits", []) or [])
    except Exception as exc:
        logger.debug("Knowledge lookup skipped for department '%s': %s", department, exc)
        return ""
    if not hits:
        return ""

    topic_tokens = {
        tok for tok in re.findall(r"[a-z0-9]{3,}", (topic_hint or "").lower()) if tok not in _TOPIC_STOPWORDS
    }
    ranked_hits = sorted(hits, key=lambda h: _rank_knowledge_hit(h, topic_tokens))[: max(1, limit)]

    lines: list[str] = ["[Department Academic & Reference Vault Context]"]
    used = len(lines[0])
    for hit in ranked_hits:
        entry = getattr(hit, "entry", hit)
        title = str(getattr(entry, "title", "") or "").strip()
        body = str(getattr(entry, "content_markdown", "") or "").strip()
        meta = getattr(entry, "metadata", None) or {}
        sources = meta.get("sources") if isinstance(meta, dict) else None
        src_note = f" (Sources: {', '.join(str(s) for s in sources[:3])})" if sources else ""
        snippet = f"- {title}{src_note}: {body[:750]}"
        if used + len(snippet) + 2 > max_chars:
            remain = max_chars - used - 2
            if remain > 60:
                lines.append(snippet[:remain].rstrip() + "...")
            break
        lines.append(snippet)
        used += len(snippet) + 1
    return "\n".join(lines) if len(lines) > 1 else ""


def execute_campaign_task_via_coordinator(
    c: Any,
    camp: LearningCampaignRecord,
    task_item: LearningCampaignTaskRecord,
    auth: TrustedAuthContext,
) -> CampaignTaskExecutionOutcome:
    """Execute one LearningCampaignTaskRecord cleanly inside ApplicationCoordinator with department routing."""
    target_agent_id = _DEPARTMENT_AGENT_MAP.get(task_item.department.lower(), "service.delivery_coordinator")
    agent_rec = c.agent_registry.get_agent(target_agent_id)
    cap_hints = (
        list(agent_rec.manifest.capabilities.skills[:1])
        if agent_rec is not None and agent_rec.manifest.capabilities.skills
        else ["workspace_artifact_authoring"]
    )
    agent_limit = float(agent_rec.manifest.limits.timeout_seconds) if agent_rec is not None else 600.0
    step_timeout = min(float(camp.limits.step_timeout_seconds), agent_limit, 3600.0)

    knowledge_ctx = _build_department_knowledge_context(
        c,
        task_item.department,
        auth,
        max_chars=1800,
        topic_hint=f"{task_item.capability_id} {task_item.title}",
    )
    grounded_prompt = (
        f"{knowledge_ctx}\n\n{task_item.prompt}" if knowledge_ctx else task_item.prompt
    )

    expected_outputs = list(task_item.expected_outputs or ["workspace/{task_id}/outputs/result.md"])
    criteria = list(task_item.acceptance_criteria or ["Deliverable verified cleanly on disk."])
    step_spec = PipelineStepInput(
        step_id="step_01_practice",
        title=task_item.title[:180],
        description=grounded_prompt[:3900],
        depends_on=[],
        required_capabilities=cap_hints,
        expected_outputs=expected_outputs,
        allowed_write_paths=expected_outputs,
        required_tools=[],
        acceptance_criteria=criteria,
        proposed_agent_ids=[target_agent_id],
        timeout_seconds=step_timeout,
    )
    meta: dict[str, Any] = {
        "campaign_id": camp.campaign_id,
        "campaign_task_id": task_item.campaign_task_id,
        "capability_id": task_item.capability_id,
        "learning_stage": task_item.stage,
        "execution_evidence_mode": task_item.execution_evidence_mode,
    }
    if task_item.skill_id:
        meta["requested_skills"] = [task_item.skill_id]

    res = c.coordinator.execute_pipeline(
        PipelineExecutionRequest(
            prompt=grounded_prompt[:1750],
            title=task_item.title[:190],
            auth_context=auth,
            steps=[step_spec],
            required_outputs=expected_outputs,
            acceptance_criteria=criteria,
            auto_plan=False,
            orchestration_mode="team",
            auto_meeting=False,
            safe_retry=False,
            max_retries=0,
            timeout_seconds=step_timeout,
            metadata=meta,
        )
    )

    exps = c.store.learning.list_experiences(limit=25)
    matched_exp = next((e for e in exps if e.task_id == res.task_id), None)
    if matched_exp is None:
        # Ensure experience row always links campaign metadata even when runtime capture deferred
        matched_exp = c.experience_capture.capture_from_task_outcome(
            task_id=res.task_id,
            run_id=res.run_id,
            task_title=task_item.title,
            task_description=task_item.prompt,
            task_status=res.task_status,
            department=task_item.department,
            agent_ids=[target_agent_id],
            qa_status=res.qa_status or "UNKNOWN",
            retrospective_id=res.retrospective_id,
            capability_tags=[task_item.capability_id],
            skills_invoked=[task_item.skill_id] if task_item.skill_id else [],
            error_code=res.error_code,
            error_message=res.error_message,
            campaign_id=camp.campaign_id,
            campaign_task_id=task_item.campaign_task_id,
            execution_evidence_mode=task_item.execution_evidence_mode,
            auth_context=auth,
            auto_analyze_threshold=camp.limits.min_pattern_occurrences,
        )

    err_haystack = f"{res.error_code or ''} {res.error_message or ''}".upper()
    is_res_exhausted = any(
        tok in err_haystack for tok in ("RATE_LIMIT", "RESOURCE_EXHAUSTED", "QUOTA", "BUDGET", "429", "CAPACITY")
    )
    succeeded = res.task_status == "COMPLETED"
    summary_text = (
        f"task={res.task_id} status={res.task_status} qa={res.qa_status} artifacts={res.artifact_ids}"
    )
    return CampaignTaskExecutionOutcome(
        succeeded=succeeded,
        runtime_task_id=res.task_id,
        experience_id=matched_exp.experience_id if matched_exp else None,
        skill_id=task_item.skill_id,
        outcome_summary=summary_text[:500],
        tokens_used=matched_exp.total_tokens if matched_exp else None,
        error_code=res.error_code,
        error_message=res.error_message,
        resource_exhausted=is_res_exhausted,
    )


def create_learning_router(
    container_getter: Callable[[], Any],
    *,
    auth_resolver: Callable[[Request], Any],
    background_submitter: Callable[[Callable[[], Any]], Any] | None = None,
) -> APIRouter:
    """Create thin FastAPI router exposing Continuous Learning, Skills Lifecycle, and Budget endpoints."""
    router = APIRouter(prefix="/api/v1", tags=["continuous-learning"])

    def _ctx(request: Request) -> tuple[Any, Any]:
        auth = auth_resolver(request)
        return container_getter(), auth

    @router.get("/learning/overview")
    def get_learning_overview(request: Request) -> dict[str, Any]:
        c, auth = _ctx(request)
        try:
            get_read_service(c)._authorize_read(auth, "knowledge.read", "learning:overview")
            c.capability_registry.ensure_seeded()
            counts = c.store.learning.get_learning_overview_counts()
            latest_asm = c.store.learning.get_latest_assessment()
            dto = LearningOverviewDTO(**counts, latest_assessment=latest_asm)
            return dto.model_dump(mode="json")
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.get("/learning/experiences")
    def list_experiences(
        request: Request,
        department: str | None = Query(default=None),
        classification: str | None = Query(default=None),
        campaign_id: str | None = Query(default=None),
        limit: int = Query(default=60, ge=1, le=500),
    ) -> list[dict[str, Any]]:
        c, auth = _ctx(request)
        try:
            get_read_service(c)._authorize_read(auth, "knowledge.read", "learning:experiences")
            items = c.store.learning.list_experiences(
                department=department,
                classification=classification,
                campaign_id=campaign_id,
                limit=limit,
            )
            return [item.model_dump(mode="json") for item in items]
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.get("/learning/capabilities")
    def list_capabilities(
        request: Request,
        department: str | None = Query(default=None),
        level: int | None = Query(default=None, ge=1, le=7),
        status: str | None = Query(default=None),
    ) -> list[dict[str, Any]]:
        c, auth = _ctx(request)
        try:
            get_read_service(c)._authorize_read(auth, "knowledge.read", "learning:capabilities")
            items = c.capability_registry.list_capabilities(department=department, level=level, status=status)
            return [item.model_dump(mode="json") for item in items]
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.post("/learning/assessments", status_code=201)
    def run_capability_assessment(request: Request, body: dict[str, Any] | None = None) -> dict[str, Any]:
        c, auth = _ctx(request)
        try:
            get_read_service(c)._authorize_read(auth, "knowledge.write", "learning:assessment")
            scope = str((body or {}).get("scope") or "full_village").strip() or "full_village"
            rec = c.capability_registry.run_initial_assessment(auth_context=auth, scope=scope)
            return rec.model_dump(mode="json")
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.get("/learning/assessments/latest")
    def get_latest_assessment(request: Request) -> dict[str, Any]:
        c, auth = _ctx(request)
        try:
            get_read_service(c)._authorize_read(auth, "knowledge.read", "learning:assessment:latest")
            rec = c.store.learning.get_latest_assessment()
            if rec is None:
                raise HTTPException(
                    status_code=404,
                    detail={"error_code": "ASSESSMENT_NOT_FOUND", "message": "No capability assessment recorded yet."},
                )
            return rec.model_dump(mode="json")
        except HTTPException:
            raise
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.get("/learning/campaigns")
    def list_campaigns(
        request: Request,
        status: str | None = Query(default=None),
        limit: int = Query(default=50, ge=1, le=200),
    ) -> list[dict[str, Any]]:
        c, auth = _ctx(request)
        try:
            get_read_service(c)._authorize_read(auth, "task.read", "learning:campaigns")
            return [item.model_dump(mode="json") for item in c.learning_campaigns.list_campaigns(status=status, limit=limit)]
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.get("/learning/campaigns/{campaign_id}")
    def get_campaign_detail(campaign_id: str, request: Request) -> dict[str, Any]:
        c, auth = _ctx(request)
        try:
            get_read_service(c)._authorize_read(auth, "task.read", f"learning:campaign:{campaign_id}")
            camp = c.learning_campaigns.get_campaign(campaign_id)
            if camp is None:
                raise ValueError(f"Campaign '{campaign_id}' does not exist.")
            tasks = c.learning_campaigns.list_campaign_tasks(campaign_id)
            return {
                "campaign": camp.model_dump(mode="json"),
                "tasks": [t.model_dump(mode="json") for t in tasks],
            }
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.post("/learning/campaigns", status_code=201)
    def create_campaign(request: Request, body: dict[str, Any]) -> dict[str, Any]:
        c, auth = _ctx(request)
        try:
            get_read_service(c)._authorize_read(auth, "task.create", "learning:campaign:create")
            nested_limits = body.get("limits") if isinstance(body.get("limits"), dict) else {}

            def _lim(key: str, default: Any) -> Any:
                return body[key] if body.get(key) is not None else nested_limits.get(key, default)

            limits = CampaignLimits(
                max_tasks_per_wave=int(_lim("max_tasks_per_wave", 6)),
                max_retries_per_task=int(_lim("max_retries_per_task", 1)),
                max_consecutive_failures=int(_lim("max_consecutive_failures", 2)),
                step_timeout_seconds=float(_lim("step_timeout_seconds", 600.0)),
                max_tokens_per_wave=(
                    int(_lim("max_tokens_per_wave", None))
                    if _lim("max_tokens_per_wave", None) is not None
                    else None
                ),
                max_failure_rate=float(_lim("max_failure_rate", 0.6)),
            )
            depts = [str(d).strip() for d in (body.get("target_departments") or []) if str(d).strip()]
            cap_ids = [str(x).strip() for x in (body.get("target_capability_ids") or []) if str(x).strip()]
            track = str(body.get("track") or "standard").strip()
            camp = c.learning_campaigns.create_campaign(
                title=str(body.get("title") or "AI-Village Autonomous Training Wave"),
                goal=str(body.get("goal") or "Practice missing capabilities across departments and verify outcomes."),
                auth_context=auth,
                target_departments=depts,
                target_capability_ids=cap_ids,
                limits=limits,
                auto_approve=bool(body.get("auto_approve", True)),
            )
            generated: list[LearningCampaignTaskRecord] = []
            if body.get("auto_generate_wave", True):
                tasks = c.task_generator.generate_wave(
                    campaign_id=camp.campaign_id,
                    departments=depts,
                    max_tasks=limits.max_tasks_per_wave,
                    wave_number=1,
                    track=track,
                )
                generated = c.learning_campaigns.enqueue_tasks(camp.campaign_id, tasks, auth_context=auth)
                camp = c.learning_campaigns.get_campaign(camp.campaign_id) or camp
            return {
                "campaign": camp.model_dump(mode="json"),
                "generated_tasks": [t.model_dump(mode="json") for t in generated],
            }
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.post("/learning/campaigns/{campaign_id}/generate-wave")
    def generate_campaign_wave(campaign_id: str, request: Request, body: dict[str, Any] | None = None) -> dict[str, Any]:
        c, auth = _ctx(request)
        try:
            get_read_service(c)._authorize_read(auth, "task.create", f"learning:campaign:{campaign_id}:generate")
            camp = c.learning_campaigns.get_campaign(campaign_id)
            if camp is None:
                raise ValueError(f"Campaign '{campaign_id}' does not exist.")
            existing = c.learning_campaigns.list_campaign_tasks(campaign_id)
            next_wave = max((t.wave_number for t in existing), default=0) + 1
            depts = [str(d).strip() for d in ((body or {}).get("departments") or camp.target_departments) if str(d).strip()]
            max_tasks = int((body or {}).get("max_tasks") or camp.limits.max_tasks_per_wave)
            track = str((body or {}).get("track") or "standard").strip()
            tasks = c.task_generator.generate_wave(
                campaign_id=campaign_id,
                departments=depts,
                max_tasks=max_tasks,
                wave_number=next_wave,
                track=track,
            )
            added = c.learning_campaigns.enqueue_tasks(campaign_id, tasks, auth_context=auth)
            updated = c.learning_campaigns.get_campaign(campaign_id) or camp
            return {
                "campaign": updated.model_dump(mode="json"),
                "added_tasks": [t.model_dump(mode="json") for t in added],
            }
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.post("/learning/campaigns/{campaign_id}/start")
    def start_campaign_wave(campaign_id: str, request: Request, body: dict[str, Any] | None = None) -> dict[str, Any]:
        c, auth = _ctx(request)
        try:
            get_read_service(c)._authorize_read(auth, "task.create", f"learning:campaign:{campaign_id}:start")
            camp = c.learning_campaigns.get_campaign(campaign_id)
            if camp is None:
                raise ValueError(f"Campaign '{campaign_id}' does not exist.")
            existing_tasks = c.learning_campaigns.list_campaign_tasks(campaign_id)
            if not any(t.status == "PENDING" for t in existing_tasks):
                next_wave = max((t.wave_number for t in existing_tasks), default=0) + 1
                gen = c.task_generator.generate_wave(
                    campaign_id=campaign_id,
                    departments=camp.target_departments,
                    max_tasks=camp.limits.max_tasks_per_wave,
                    wave_number=next_wave,
                )
                if gen:
                    c.learning_campaigns.enqueue_tasks(campaign_id, gen, auth_context=auth)

            mode = str((body or {}).get("execute_mode") or "background").strip().lower()
            max_tasks = (body or {}).get("max_tasks")
            exec_cap = int(max_tasks) if max_tasks is not None else None

            def _run_sync() -> LearningCampaignRecord:
                out_camp = c.learning_campaigns.run_wave(
                    campaign_id,
                    executor=lambda cm, ti, au: execute_campaign_task_via_coordinator(c, cm, ti, au),
                    auth_context=auth,
                    max_tasks=exec_cap,
                )
                try:
                    c.skill_factory.extract_candidates_from_patterns(
                        auth_context=auth,
                        min_occurrences=camp.limits.min_pattern_occurrences,
                        max_candidates=2,
                    )
                except Exception as exc:
                    logger.debug("Post-wave candidate extraction deferred: %s", exc)
                return out_camp

            if mode == "background" and background_submitter is not None:
                running_camp = c.learning_campaigns.transition_status(
                    campaign_id,
                    "QUEUED",
                    auth_context=auth,
                    reason="Queued for background training wave execution.",
                )
                background_submitter(_run_sync)
                return {"accepted": True, "execute_mode": "background", "campaign": running_camp.model_dump(mode="json")}

            done_camp = _run_sync()
            return {
                "accepted": True,
                "execute_mode": "sync",
                "campaign": done_camp.model_dump(mode="json"),
                "tasks": [t.model_dump(mode="json") for t in c.learning_campaigns.list_campaign_tasks(campaign_id)],
            }
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.post("/learning/campaigns/{campaign_id}/pause")
    def pause_campaign(campaign_id: str, request: Request, body: dict[str, Any] | None = None) -> dict[str, Any]:
        c, auth = _ctx(request)
        try:
            get_read_service(c)._authorize_read(auth, "task.transition", f"learning:campaign:{campaign_id}:pause")
            reason = str((body or {}).get("reason") or "Paused by operator.")
            return c.learning_campaigns.pause_campaign(campaign_id, auth_context=auth, reason=reason).model_dump(mode="json")
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.post("/learning/campaigns/{campaign_id}/resume")
    def resume_campaign(campaign_id: str, request: Request, body: dict[str, Any] | None = None) -> dict[str, Any]:
        c, auth = _ctx(request)
        try:
            get_read_service(c)._authorize_read(auth, "task.transition", f"learning:campaign:{campaign_id}:resume")
            mode = str((body or {}).get("execute_mode") or "background").strip().lower()
            if mode == "background" and background_submitter is not None:
                resumed = c.learning_campaigns.resume_campaign(campaign_id, auth_context=auth)
                background_submitter(
                    lambda: c.learning_campaigns.run_wave(
                        campaign_id,
                        executor=lambda cm, ti, au: execute_campaign_task_via_coordinator(c, cm, ti, au),
                        auth_context=auth,
                    )
                )
                return {"accepted": True, "execute_mode": "background", "campaign": resumed.model_dump(mode="json")}
            done_camp = c.learning_campaigns.resume_campaign(
                campaign_id,
                auth_context=auth,
                executor=lambda cm, ti, au: execute_campaign_task_via_coordinator(c, cm, ti, au),
            )
            return {
                "accepted": True,
                "execute_mode": "sync",
                "campaign": done_camp.model_dump(mode="json"),
                "tasks": [t.model_dump(mode="json") for t in c.learning_campaigns.list_campaign_tasks(campaign_id)],
            }
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.post("/learning/campaigns/{campaign_id}/cancel")
    def cancel_campaign(campaign_id: str, request: Request, body: dict[str, Any] | None = None) -> dict[str, Any]:
        c, auth = _ctx(request)
        try:
            get_read_service(c)._authorize_read(auth, "task.cancel", f"learning:campaign:{campaign_id}:cancel")
            reason = str((body or {}).get("reason") or "Cancelled by operator.")
            return c.learning_campaigns.cancel_campaign(campaign_id, auth_context=auth, reason=reason).model_dump(mode="json")
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.post("/learning/patterns/analyze")
    def analyze_learning_patterns(request: Request, body: dict[str, Any] | None = None) -> dict[str, Any]:
        c, auth = _ctx(request)
        try:
            get_read_service(c)._authorize_read(auth, "knowledge.write", "learning:patterns:analyze")
            min_occ = max(2, int((body or {}).get("min_occurrences") or 2))
            dept = (body or {}).get("department")
            outcome = c.process_service.analyze_patterns_and_suggest_improvements(
                PatternAnalysisRequest(
                    department=str(dept).strip() if dept else None,
                    min_occurrences=min_occ,
                    timestamp=datetime.now(timezone.utc),
                ),
                auth_context=auth,
            )
            return outcome.model_dump(mode="json")
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.post("/learning/skills/extract", status_code=201)
    def extract_skill_candidates(request: Request, body: dict[str, Any] | None = None) -> dict[str, Any]:
        c, auth = _ctx(request)
        try:
            get_read_service(c)._authorize_read(auth, "skill.propose", "learning:skills:extract")
            min_occ = max(2, int((body or {}).get("min_occurrences") or 2))
            dept = (body or {}).get("department")
            max_cand = max(1, min(10, int((body or {}).get("max_candidates") or 3)))
            created = c.skill_factory.extract_candidates_from_patterns(
                auth_context=auth,
                min_occurrences=min_occ,
                department=str(dept).strip() if dept else None,
                max_candidates=max_cand,
            )
            return {
                "created_count": len(created),
                "candidates": [pkg.model_dump(mode="json") for pkg in created],
            }
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.post("/learning/knowledge", status_code=201)
    def ingest_learning_knowledge(request: Request, body: dict[str, Any]) -> dict[str, Any]:
        c, auth = _ctx(request)
        try:
            get_read_service(c)._authorize_read(auth, "knowledge.write", "learning:knowledge:create")
            title = str(body.get("title") or "").strip()
            content = str(body.get("content_markdown") or "").strip()
            if not title or not content:
                raise ValueError("Knowledge title and content_markdown must not be blank.")
            dept_raw = body.get("department")
            dept = str(dept_raw).strip() if dept_raw else None
            category = str(body.get("category") or "standard").strip()
            tags = [str(t).strip() for t in (body.get("tags") or []) if str(t).strip()]
            sources = [str(s).strip() for s in (body.get("sources") or []) if str(s).strip()]
            now = datetime.now(timezone.utc)

            existing = c.evidence_vault.search_knowledge(
                KnowledgeSearchQuery(query_text=title[:120], department=dept, limit=10),
                auth_context=auth,
                timestamp=now,
            )
            for hit in getattr(existing, "hits", []) or []:
                ent = getattr(hit, "entry", hit)
                if str(getattr(ent, "title", "")).strip().lower() == title.lower() and getattr(ent, "department", None) == dept:
                    return {"created": False, "entry": ent.model_dump(mode="json")}

            meta = dict(body.get("metadata") or {}) if isinstance(body.get("metadata"), dict) else {}
            if sources:
                meta["sources"] = sources
            saved = c.evidence_vault.record_knowledge(
                auth_context=auth,
                title=title[:200],
                category=category,  # type: ignore[arg-type]
                content_markdown=content,
                timestamp=now,
                access_scope="global",
                department=dept,
                tags=tags,
                metadata=meta,
                approval_status="APPROVED",
            )
            return {"created": True, "entry": saved.model_dump(mode="json")}
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.post("/learning/collaboration/run", status_code=201)
    def run_cross_department_collaboration(request: Request, body: dict[str, Any] | None = None) -> dict[str, Any]:
        c, auth = _ctx(request)
        try:
            get_read_service(c)._authorize_read(auth, "task.create", "learning:collaboration:run")
            payload = body or {}
            scenario_name = str(payload.get("scenario") or "research_pipeline").strip().lower()
            raw_steps = payload.get("steps")
            if isinstance(raw_steps, list) and raw_steps:
                title = str(payload.get("title") or f"[COLLAB] Custom Multi-Department Workflow ({scenario_name})")
                capability_id = str(payload.get("capability_id") or "cross_dept_multi_step_delivery")
                steps_raw = raw_steps
            else:
                tpl = get_collaboration_scenario(scenario_name)
                title = str(payload.get("title") or tpl["title"])
                capability_id = str(payload.get("capability_id") or tpl["capability_id"])
                steps_raw = tpl["steps"]

            now = datetime.now(timezone.utc)
            step_specs: list[PipelineStepInput] = []
            all_outputs: list[str] = []
            all_criteria: list[str] = []
            departments_involved: list[str] = []

            for idx, item in enumerate(steps_raw, start=1):
                dept = str(item.get("department") or "service").strip().lower()
                if dept not in departments_involved:
                    departments_involved.append(dept)
                depends = [str(d) for d in (item.get("depends_on") or [])]
                fallback_agent = (
                    _COLLAB_DEPARTMENT_AGENT_MAP.get(dept, "service.doc_intelligence")
                    if depends
                    else _DEPARTMENT_AGENT_MAP.get(dept, "service.delivery_coordinator")
                )
                agent_id = str(item.get("agent_id") or fallback_agent)
                agent_rec = c.agent_registry.get_agent(agent_id)
                cap_hints = (
                    list(agent_rec.manifest.capabilities.skills[:1])
                    if agent_rec is not None and agent_rec.manifest.capabilities.skills
                    else ["workspace_artifact_authoring"]
                )
                agent_limit = float(agent_rec.manifest.limits.timeout_seconds) if agent_rec is not None else 600.0
                step_timeout = min(float(item.get("timeout_seconds") or 600.0), agent_limit, 3600.0)
                exp_outs = [str(o) for o in (item.get("expected_outputs") or [f"workspace/{{task_id}}/outputs/step_{idx:02d}.md"])]
                read_paths = [str(p) for p in (item.get("allowed_read_paths") or [])]
                crits = [str(cr) for cr in (item.get("acceptance_criteria") or ["Deliverable verified cleanly on disk."])]
                k_ctx = _build_department_knowledge_context(
                    c,
                    dept,
                    auth,
                    max_chars=900,
                    topic_hint=f"{item.get('title', '')} {str(item.get('prompt') or '')[:200]}",
                )
                step_prompt = str(item.get("prompt") or item.get("description") or f"Complete step {idx} for {dept}.")
                grounded = f"{k_ctx}\n\n{step_prompt}" if k_ctx else step_prompt
                step_specs.append(
                    PipelineStepInput(
                        step_id=str(item.get("step_id") or f"step_{idx:02d}_{dept}"),
                        title=str(item.get("title") or f"{dept.upper()} Step {idx}")[:180],
                        description=grounded[:3900],
                        depends_on=depends,
                        required_capabilities=cap_hints,
                        allowed_read_paths=read_paths,
                        expected_outputs=exp_outs,
                        allowed_write_paths=exp_outs,
                        required_tools=[],
                        acceptance_criteria=crits,
                        proposed_agent_ids=[agent_id],
                        timeout_seconds=step_timeout,
                    )
                )
                all_outputs.extend(o for o in exp_outs if o not in all_outputs)
                all_criteria.extend(cr for cr in crits if cr not in all_criteria)

            summary_prompt = (
                f"{title}\nDepartments: {', '.join(departments_involved)}.\n"
                + "\n".join(f"- {s.step_id} ({', '.join(s.proposed_agent_ids)}): {s.title}" for s in step_specs)
            )[:1750]
            queued = get_command_service(c).submit_task(
                SubmitTaskCommand(
                    prompt=summary_prompt,
                    title=title[:190],
                    acceptance_criteria=all_criteria[:50],
                    execute_immediately=False,
                    auto_plan=False,
                    orchestration_mode="team",
                    auth_context=auth,
                    timestamp=now,
                )
            )
            pipe_req = PipelineExecutionRequest(
                task_id=queued.task_id,
                prompt=summary_prompt,
                title=title[:190],
                conversation_id=queued.conversation_id,
                steps=step_specs,
                required_outputs=all_outputs,
                acceptance_criteria=all_criteria[:50],
                auto_plan=False,
                orchestration_mode="team",
                auto_meeting=bool(payload.get("auto_meeting", False)),
                safe_retry=False,
                max_retries=0,
                timeout_seconds=max((float(s.timeout_seconds or 600.0) for s in step_specs), default=600.0),
                metadata={
                    "learning_stage": "TRANSFER",
                    "collaboration_scenario": scenario_name,
                    "capability_id": capability_id,
                    "departments_involved": ",".join(departments_involved),
                },
                auth_context=auth,
                timestamp=now,
            )
            execute_mode = str(payload.get("execute_mode") or "background").strip().lower()
            if execute_mode == "background" and background_submitter is not None:
                background_submitter(lambda: c.coordinator.execute_pipeline(pipe_req))
                return {
                    "accepted": True,
                    "execute_mode": "background",
                    "task_id": queued.task_id,
                    "conversation_id": queued.conversation_id,
                    "scenario": scenario_name,
                    "departments": departments_involved,
                    "status": queued.status,
                }

            res = c.coordinator.execute_pipeline(pipe_req)
            return {
                "accepted": True,
                "execute_mode": "sync",
                "task_id": res.task_id,
                "run_id": res.run_id,
                "status": res.task_status,
                "qa_status": res.qa_status,
                "artifact_ids": res.artifact_ids,
                "scenario": scenario_name,
                "departments": departments_involved,
            }
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.get("/learning/knowledge")
    def list_learning_knowledge(
        request: Request,
        q: str = Query(default=""),
        department: str | None = Query(default=None),
        limit: int = Query(default=30, ge=1, le=100),
    ) -> dict[str, Any]:
        c, auth = _ctx(request)
        try:
            res = c.evidence_vault.search_knowledge(
                KnowledgeSearchQuery(
                    query_text=q,
                    department=department,
                    limit=limit,
                ),
                auth_context=auth,
                timestamp=datetime.now(timezone.utc),
            )
            return res.model_dump(mode="json")
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.get("/learning/compatibility")
    def list_skill_compatibility(
        request: Request,
        skill_id: str | None = Query(default=None),
        provider_id: str | None = Query(default=None),
    ) -> list[dict[str, Any]]:
        c, auth = _ctx(request)
        try:
            get_read_service(c)._authorize_read(auth, "knowledge.read", "learning:compatibility")
            items = c.store.learning.list_skill_compatibility(skill_id=skill_id, provider_id=provider_id)
            return [item.model_dump(mode="json") for item in items]
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.post("/skills/{skill_id}/{version}/review-and-benchmark")
    def review_and_benchmark_skill(
        skill_id: str,
        version: str,
        request: Request,
        body: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        c, auth = _ctx(request)
        try:
            get_read_service(c)._authorize_read(auth, "skill.propose", f"skill:{skill_id}:{version}:benchmark")
            transfer_score = (body or {}).get("transfer_score")
            it_rev, bm_rec, prop = c.skill_factory.run_technical_and_qa_pipeline(
                skill_id=skill_id,
                version=version,
                auth_context=auth,
                transfer_score=float(transfer_score) if transfer_score is not None else None,
            )
            return {
                "it_review": it_rev.model_dump(mode="json"),
                "benchmark": bm_rec.model_dump(mode="json"),
                "activation_proposal": prop.model_dump(mode="json"),
            }
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.post("/skills/{skill_id}/{version}/activate")
    def activate_skill(
        skill_id: str,
        version: str,
        request: Request,
        body: dict[str, Any],
    ) -> dict[str, Any]:
        c, auth = _ctx(request)
        try:
            proposal_id = str(body.get("proposal_id") or "").strip()
            approval_id = body.get("approval_id")
            if not proposal_id:
                raise ValueError("proposal_id is required.")
            out = c.skill_service.activate_skill_version(
                ActivateSkillRequest(
                    proposal_id=proposal_id,
                    approval_id=str(approval_id).strip() if approval_id else None,
                    timestamp=datetime.now(timezone.utc),
                ),
                auth_context=auth,
            )
            return out.model_dump(mode="json")
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.post("/skills/{skill_id}/rollback")
    def rollback_skill(skill_id: str, request: Request, body: dict[str, Any] | None = None) -> dict[str, Any]:
        c, auth = _ctx(request)
        try:
            reason = str((body or {}).get("reason") or "Operator rolled back degraded skill version.")
            target_ver = (body or {}).get("target_version")
            out = c.skill_service.rollback_skill(
                RollbackSkillRequest(
                    skill_id=skill_id,
                    target_version=str(target_ver) if target_ver else None,
                    reason=reason,
                    timestamp=datetime.now(timezone.utc),
                ),
                auth_context=auth,
            )
            return out.model_dump(mode="json")
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.post("/skills/{skill_id}/disable")
    def disable_skill(skill_id: str, request: Request, body: dict[str, Any]) -> dict[str, Any]:
        c, auth = _ctx(request)
        try:
            version = str(body.get("version") or "").strip()
            if not version:
                ptr = c.skill_service.get_active_pointer(skill_id)
                version = ptr.active_version if ptr and ptr.active_version else ""
            if not version:
                raise ValueError(f"No active version specified for '{skill_id}'.")
            reason = str(body.get("reason") or "Disabled by operator.")
            pkg = c.skill_service.disable_skill(
                skill_id,
                version,
                reason=reason,
                auth_context=auth,
                timestamp=datetime.now(timezone.utc),
            )
            return pkg.model_dump(mode="json")
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.get("/skills/{skill_id}/health")
    def get_skill_health(skill_id: str, request: Request) -> dict[str, Any]:
        c, auth = _ctx(request)
        try:
            get_read_service(c)._authorize_read(auth, "knowledge.read", f"skill:{skill_id}:health")
            return c.skill_factory.evaluate_skill_health_and_regressions(
                skill_id=skill_id,
                auth_context=auth,
            )
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.get("/skills/{skill_id}/benchmark")
    def get_skill_benchmark(skill_id: str, request: Request, version: str | None = None) -> dict[str, Any]:
        c, auth = _ctx(request)
        try:
            get_read_service(c)._authorize_read(auth, "knowledge.read", f"skill:{skill_id}:benchmark")
            ptr = c.skill_service.get_active_pointer(skill_id)
            active_version = ptr.active_version if ptr else None
            if version:
                records = c.skill_service.list_benchmarks(skill_id, version)
            else:
                pkgs = c.skill_service.list_packages(skill_id=skill_id)
                by_id: dict[str, Any] = {}
                for pkg in pkgs:
                    for rec in c.skill_service.list_benchmarks(skill_id, pkg.version):
                        by_id[rec.benchmark_id] = rec
                records = list(by_id.values())
            serialized = sorted(
                (rec.model_dump(mode="json") for rec in records),
                key=lambda item: (str(item.get("recorded_at") or ""), str(item.get("benchmark_id") or "")),
                reverse=True,
            )
            return {
                "skill_id": skill_id,
                "active_version": active_version,
                "requested_version": version,
                "benchmark_count": len(serialized),
                "latest": serialized[0] if serialized else None,
                "benchmarks": serialized,
            }
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.get("/resources/budgets")
    def list_resource_budgets(request: Request) -> list[dict[str, Any]]:
        c, auth = _ctx(request)
        try:
            get_read_service(c)._authorize_read(auth, "task.read", "resources:budgets:list")
            return [p.model_dump(mode="json") for p in c.store.resources.list_policies()]
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.post("/resources/budgets", status_code=201)
    def register_resource_budget(request: Request, body: dict[str, Any]) -> dict[str, Any]:
        c, auth = _ctx(request)
        try:
            get_read_service(c)._authorize_read(auth, "task.create", "resources:budgets:create")
            req = RegisterBudgetPolicyRequest.model_validate(
                {**body, "timestamp": body.get("timestamp") or datetime.now(timezone.utc)}
                if "timestamp" in RegisterBudgetPolicyRequest.model_fields
                else body
            )
            policy = c.resources_service.register_budget_policy(req, auth_context=auth)
            return policy.model_dump(mode="json")
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    return router
