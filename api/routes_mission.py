"""Phase 12 / P12.01 Mission Control HTTP routes for Overview, Chat, Tasks, Agents, Meetings, and Approvals."""

from __future__ import annotations

from datetime import datetime, timezone
import logging
import os
from pathlib import Path
import re
import shutil
from typing import Any, Callable, Literal

from fastapi import APIRouter, HTTPException, Query, Request

from api.auth import (
    execute_governed_action,
    get_command_service,
    get_read_service,
    map_domain_exception,
)
from api.schemas import (
    ChatMessageHttpRequest,
    CreateProjectRequest,
    CreateWorktreeHttpRequest,
    DecideApprovalHttpRequest,
    InterruptTaskHttpRequest,
    MergeWorktreeHttpRequest,
    ResolveTaskIncidentHttpRequest,
    SubmitTaskHttpRequest,
    TransitionTaskHttpRequest,
)
from core.contracts.references import ProjectRef
from core.contracts.identifiers import new_project_id
from core.governance.approvals import ApprovalError
from core.governance.manager import GovernanceAuditError, PermissionDeniedError
from core.governance.models import TrustedAuthContext
from core.runtime.contracts_app import (
    GetProcessHandoffStatusQuery,
    GetQaResultQuery,
    GetResourceUsageQuery,
    GetRunQuery,
    GetTaskQuery,
    GetTaskTimelineQuery,
    GetWorkerStatusQuery,
    ListTasksQuery,
    RequestInterruptCommand,
    ResolveTaskIncidentCommand,
    SubmitTaskCommand,
)
from core.runtime.pipeline import PipelineExecutionRequest
from core.skills.models import ActivateSkillRequest, SkillError
from core.tasks.transitions import ExecutionEvidence, TransitionContext
from engines.antigravity.diagnostics import redact_secrets

logger = logging.getLogger(__name__)


def _settle_skill_approval_if_applicable(
    c: Any,
    *,
    decision_record: Any,
    decision: Literal["APPROVED", "REJECTED"],
    reason: str,
    auth: TrustedAuthContext,
    timestamp: datetime,
) -> dict[str, Any]:
    """Immediately activate or reject an approved/rejected ``skill.activate`` proposal when present."""
    payload = decision_record.model_dump(mode="json")
    approval_id = str(getattr(decision_record, "approval_id", "") or "")
    store = getattr(c, "store", None)
    approvals_repo = getattr(store, "approvals", None) if store is not None else None
    skill_service = getattr(c, "skill_service", None)
    if not approval_id or approvals_repo is None or skill_service is None:
        return payload

    approval_req = approvals_repo.get_approval(approval_id)
    if approval_req is None or approval_req.action != "skill.activate":
        return payload

    proposals = skill_service.list_pending_skill_approvals(include_non_sensitive=True)
    proposal = next((p for p in proposals if p.approval_id == approval_id), None)
    if proposal is None:
        return payload

    try:
        if decision == "APPROVED":
            outcome = skill_service.activate_skill_version(
                ActivateSkillRequest(
                    proposal_id=proposal.proposal_id,
                    approval_id=approval_id,
                    timestamp=timestamp,
                ),
                auth_context=auth,
            )
            refreshed = approvals_repo.get_approval(approval_id)
            if refreshed is not None:
                payload["status"] = refreshed.status
                payload["consumed_at"] = (
                    refreshed.consumed_at.isoformat() if refreshed.consumed_at is not None else None
                )
            else:
                payload["status"] = "CONSUMED"
            payload["skill_activation"] = {
                "skill_id": outcome.package.skill_id,
                "version": outcome.package.version,
                "proposal_id": proposal.proposal_id,
                "lifecycle_status": outcome.package.lifecycle_status,
                "active_version": outcome.active_pointer.active_version,
            }
        else:
            pkg = skill_service.reject_skill(
                proposal.skill_id,
                proposal.version,
                reason=reason,
                auth_context=auth,
                timestamp=timestamp,
            )
            payload["skill_activation"] = {
                "skill_id": pkg.skill_id,
                "version": pkg.version,
                "proposal_id": proposal.proposal_id,
                "lifecycle_status": pkg.lifecycle_status,
                "active_version": None,
            }
    except (SkillError, ApprovalError, PermissionDeniedError, GovernanceAuditError, ValueError) as exc:
        safe_msg = redact_secrets(str(exc))
        logger.warning(
            "Approval '%s' decided as '%s' but skill settlement failed for proposal '%s': %s",
            approval_id,
            decision,
            proposal.proposal_id,
            safe_msg,
        )
        payload["skill_activation_error"] = {
            "error_code": str(getattr(exc, "error_code", type(exc).__name__)),
            "message": safe_msg,
        }
    return payload


def create_mission_router(
    container_getter: Callable[[], Any],
    *,
    auth_resolver: Callable[[Request], Any],
    background_submitter: Callable[[Callable[[], Any]], Any] | None = None,
) -> APIRouter:
    """Create thin FastAPI router delegating Mission Control reads & commands to Application services."""
    router = APIRouter(prefix="/api/v1", tags=["mission-control"])

    def _ctx(request: Request) -> tuple[Any, Any]:
        auth = auth_resolver(request)
        return container_getter(), auth

    @router.get("/health")
    def health(request: Request) -> dict[str, Any]:
        c, auth = _ctx(request)
        try:
            overview = get_read_service(c).get_mission_control_overview(auth)
            return {
                "status": "ok",
                "schema_version": c.schema_version,
                "latest_sequence_number": overview.latest_sequence_number,
                "total_tasks": overview.total_tasks,
            }
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.get("/overview")
    def get_overview(request: Request) -> dict[str, Any]:
        c, auth = _ctx(request)
        try:
            return get_read_service(c).get_mission_control_overview(auth).model_dump(mode="json")
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.get("/search")
    def global_search(
        request: Request,
        q: str = Query(default="", max_length=200),
        entity_type: str | None = Query(default=None),
        limit: int = Query(default=50, ge=1, le=200),
    ) -> dict[str, Any]:
        c, auth = _ctx(request)
        try:
            return get_read_service(c).global_search(auth, q=q, entity_type=entity_type, limit=limit).model_dump(mode="json")
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.get("/projects")
    def list_projects(request: Request) -> list[dict[str, Any]]:
        c, auth = _ctx(request)
        try:
            return [p.model_dump(mode="json") for p in get_read_service(c).list_projects(auth)]
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.post("/projects", status_code=201)
    def create_project(body: CreateProjectRequest, request: Request) -> dict[str, Any]:
        c, auth = _ctx(request)
        try:
            pid = body.project_id or new_project_id()

            def _op() -> ProjectRef:
                return c.store.metadata.save_project(
                    ProjectRef(project_id=pid, name=body.name, description=body.description)
                )

            saved = execute_governed_action(
                c,
                auth_context=auth,
                action="task.create",
                resource=f"project:{pid}",
                risk_summary=f"Create/update project {pid}",
                action_fn=_op,
            )
            return saved.model_dump(mode="json")
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.get("/conversations")
    def list_conversations(request: Request) -> list[dict[str, Any]]:
        c, auth = _ctx(request)
        try:
            get_read_service(c)._authorize_read(auth, "task.read", "conversations:list")
            convs = c.store.reception.list_conversations()
            return [cv.model_dump(mode="json") for cv in convs]
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.get("/conversations/{conversation_id}")
    def get_conversation_detail(conversation_id: str, request: Request) -> dict[str, Any]:
        c, auth = _ctx(request)
        try:
            get_read_service(c)._authorize_read(auth, "task.read", f"conversation:{conversation_id}")
            conv = c.reception_service.get_conversation(conversation_id, auth_context=auth)
            if conv is None:
                raise KeyError(f"Conversation '{conversation_id}' not found.")
            turns = c.reception_service.list_conversation_turns(conversation_id, auth_context=auth)
            return {
                "conversation": conv.model_dump(mode="json"),
                "turns": [t.model_dump(mode="json") for t in turns],
            }
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    _UPLOAD_REF_RE = re.compile(r"^workspace/uploads/(upl_[a-f0-9]{14}_([A-Za-z0-9._-]+))$")
    _SAFE_SKILL_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9._-]{0,80}$")

    def _enrich_prompt_with_skills(prompt: str, skills: list[str]) -> str:
        from engines.antigravity.skill_bridge import extract_slash_skill_names

        merged: list[str] = []
        for sk in [*skills, *extract_slash_skill_names(prompt)]:
            cleaned = str(sk).strip()
            if _SAFE_SKILL_RE.fullmatch(cleaned) and cleaned not in merged:
                merged.append(cleaned)
        if not merged:
            return prompt
        tags = ", ".join(f"/{s}" for s in merged[:12])
        suffix = f"\n\n[Kỹ năng được gọi: {tags} — ưu tiên áp dụng SKILL.md trong .agents/skills/]"
        if suffix in prompt or len(prompt) + len(suffix) > 16000:
            return prompt[:16000]
        return f"{prompt}{suffix}"

    def _stage_uploaded_inputs(
        workspace_root: Path,
        task_id: str,
        input_references: list[str],
    ) -> tuple[list[str], str]:
        uploads_dir = (workspace_root / "workspace" / "uploads").resolve()
        inputs_dir = (workspace_root / "workspace" / task_id / "inputs").resolve()
        remapped: list[str] = []
        staged_lines: list[str] = []
        used_names: set[str] = set()
        for raw_ref in input_references:
            norm = raw_ref.strip().replace("\\", "/")
            match = _UPLOAD_REF_RE.fullmatch(norm)
            if not match:
                if norm and norm not in remapped:
                    remapped.append(norm)
                continue
            stored_name, orig_name = match.group(1), match.group(2)
            src = (uploads_dir / stored_name).resolve()
            if not src.is_file() or not src.is_relative_to(uploads_dir):
                continue
            inputs_dir.mkdir(parents=True, exist_ok=True)
            dest_name = orig_name
            stem = Path(orig_name).stem
            ext = Path(orig_name).suffix
            counter = 2
            while dest_name.lower() in used_names:
                dest_name = f"{stem}_{counter}{ext}"
                counter += 1
            used_names.add(dest_name.lower())
            dest = (inputs_dir / dest_name).resolve()
            if not dest.is_relative_to(inputs_dir):
                continue
            shutil.copy2(src, dest)
            rel_out = f"workspace/{task_id}/inputs/{dest_name}"
            remapped.append(rel_out)
            staged_lines.append(f"- {dest_name} (relative: {rel_out}, disk: {dest})")
        footer = ("\n\n[Tệp / Ảnh đính kèm]\n" + "\n".join(staged_lines)) if staged_lines else ""
        return remapped, footer

    def _run_submit_and_maybe_bg(
        c: Any,
        auth: Any,
        cmd: SubmitTaskCommand,
        execute_mode: str,
        requested_skills: list[str] | None = None,
    ) -> dict[str, Any]:
        skills_list = list(requested_skills or [])
        enriched_prompt = _enrich_prompt_with_skills(cmd.prompt, skills_list)
        has_uploads = any(_UPLOAD_REF_RE.fullmatch(r.strip().replace("\\", "/")) for r in cmd.input_references)

        if execute_mode == "sync" and not has_uploads:
            sync_cmd = cmd.model_copy(update={"prompt": enriched_prompt, "execute_immediately": True})
            return get_command_service(c).submit_task(sync_cmd).model_dump(mode="json")

        queued_cmd = cmd.model_copy(
            update={
                "prompt": enriched_prompt,
                "input_references": [
                    r for r in cmd.input_references if not _UPLOAD_REF_RE.fullmatch(r.strip().replace("\\", "/"))
                ]
                if has_uploads
                else list(cmd.input_references),
                "execute_immediately": False,
            }
        )
        queued_res = get_command_service(c).submit_task(queued_cmd)
        staged_refs, attach_footer = _stage_uploaded_inputs(
            c.config.workspace_root,
            queued_res.task_id,
            list(cmd.input_references),
        )
        final_prompt = (
            f"{enriched_prompt}{attach_footer}"
            if attach_footer and len(enriched_prompt) + len(attach_footer) <= 16000
            else enriched_prompt[:16000]
        )

        if execute_mode in {"background", "sync"}:
            req = PipelineExecutionRequest(
                task_id=queued_res.task_id,
                prompt=final_prompt,
                title=cmd.title,
                conversation_id=queued_res.conversation_id,
                project_id=cmd.project_id,
                priority=cmd.priority,
                acceptance_criteria=cmd.acceptance_criteria,
                input_references=staged_refs,
                auto_plan=cmd.auto_plan,
                orchestration_mode=cmd.orchestration_mode,
                auth_context=auth,
                timestamp=datetime.now(timezone.utc),
            )
            if execute_mode == "sync":
                res = c.coordinator.execute_pipeline(req)
                return queued_res.model_copy(
                    update={"status": res.task_status, "run_id": res.run_id}
                ).model_dump(mode="json")
            if background_submitter is not None:
                background_submitter(lambda: c.coordinator.execute_pipeline(req))
            else:
                c.coordinator.execute_pipeline(req)
        return queued_res.model_dump(mode="json")

    @router.post("/chat/messages", status_code=201)
    def post_chat_message(body: ChatMessageHttpRequest, request: Request) -> dict[str, Any]:
        c, auth = _ctx(request)
        try:
            cmd = SubmitTaskCommand(
                prompt=body.message,
                title=body.title,
                conversation_id=body.conversation_id,
                project_id=body.project_id,
                priority=body.priority,
                input_references=body.input_references,
                auto_plan=body.auto_plan,
                orchestration_mode=body.orchestration_mode,
                auth_context=auth,
                timestamp=datetime.now(timezone.utc),
            )
            return _run_submit_and_maybe_bg(c, auth, cmd, body.execute_mode, requested_skills=body.skills)
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.get("/tasks")
    def list_tasks(
        request: Request,
        status: str | None = Query(default=None),
        priority: str | None = Query(default=None),
        project_id: str | None = Query(default=None),
        conversation_id: str | None = Query(default=None),
        offset: int = Query(default=0, ge=0, le=100000),
        limit: int = Query(default=50, ge=1, le=500),
    ) -> dict[str, Any]:
        c, auth = _ctx(request)
        try:
            page = get_read_service(c).list_tasks(
                ListTasksQuery(
                    status=status,  # type: ignore[arg-type]
                    priority=priority,  # type: ignore[arg-type]
                    project_id=project_id,
                    conversation_id=conversation_id,
                    offset=offset,
                    limit=limit,
                    auth_context=auth,
                )
            )
            return page.model_dump(mode="json")
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.post("/tasks", status_code=201)
    def submit_task(body: SubmitTaskHttpRequest, request: Request) -> dict[str, Any]:
        c, auth = _ctx(request)
        try:
            cmd = SubmitTaskCommand(
                prompt=body.prompt,
                title=body.title,
                conversation_id=body.conversation_id,
                project_id=body.project_id,
                priority=body.priority,
                acceptance_criteria=body.acceptance_criteria,
                input_references=body.input_references,
                idempotency_key=body.idempotency_key,
                auto_plan=body.auto_plan,
                orchestration_mode=body.orchestration_mode,
                auth_context=auth,
                timestamp=datetime.now(timezone.utc),
            )
            return _run_submit_and_maybe_bg(c, auth, cmd, body.execute_mode, requested_skills=body.skills)
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.get("/tasks/{task_id}")
    def get_task(task_id: str, request: Request) -> dict[str, Any]:
        c, auth = _ctx(request)
        try:
            return get_read_service(c).get_task(GetTaskQuery(task_id=task_id, auth_context=auth)).model_dump(mode="json")
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.get("/tasks/{task_id}/checklist")
    def get_task_checklist(task_id: str, request: Request) -> dict[str, Any]:
        c, auth = _ctx(request)
        try:
            return get_read_service(c).get_task_checklist(task_id, auth).model_dump(mode="json")
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.get("/tasks/{task_id}/timing")
    def get_task_timing(task_id: str, request: Request) -> dict[str, Any]:
        c, auth = _ctx(request)
        try:
            return get_read_service(c).get_task_timing(task_id, auth).model_dump(mode="json")
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.get("/tasks/{task_id}/timeline")
    def get_task_timeline(
        task_id: str,
        request: Request,
        after_sequence: int = Query(default=0, ge=0),
        limit: int = Query(default=200, ge=1, le=1000),
    ) -> dict[str, Any]:
        c, auth = _ctx(request)
        try:
            return get_read_service(c).get_task_timeline(
                GetTaskTimelineQuery(
                    task_id=task_id,
                    after_sequence=after_sequence,
                    limit=limit,
                    auth_context=auth,
                )
            ).model_dump(mode="json")
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.get("/tasks/{task_id}/runs")
    def list_task_runs(task_id: str, request: Request) -> list[dict[str, Any]]:
        c, auth = _ctx(request)
        try:
            rs = get_read_service(c)
            rs._authorize_read(auth, "task.read", f"task:{task_id}:runs", task_id=task_id)
            if c.store.tasks.get_task(task_id) is None:
                raise KeyError(f"Task '{task_id}' not found.")
            runs = c.store.runs.list_runs_for_task(task_id)
            return [rs.get_run(GetRunQuery(run_id=r.run_id, auth_context=auth)).model_dump(mode="json") for r in runs]
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.get("/tasks/{task_id}/qa")
    def get_task_qa(task_id: str, request: Request) -> dict[str, Any]:
        c, auth = _ctx(request)
        try:
            return get_read_service(c).get_qa_result(GetQaResultQuery(task_id=task_id, auth_context=auth)).model_dump(mode="json")
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.get("/tasks/{task_id}/deliverables")
    def get_task_deliverables(task_id: str, request: Request) -> dict[str, Any]:
        c, auth = _ctx(request)
        try:
            return get_read_service(c).get_task_deliverables(auth, task_id).model_dump(mode="json")
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.get("/tasks/{task_id}/handoffs")
    def get_task_handoffs(task_id: str, request: Request) -> dict[str, Any]:
        c, auth = _ctx(request)
        try:
            return get_read_service(c).get_process_handoff_status(
                GetProcessHandoffStatusQuery(task_id=task_id, auth_context=auth)
            ).model_dump(mode="json")
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.get("/tasks/{task_id}/resources")
    def get_task_resources(task_id: str, request: Request) -> dict[str, Any]:
        c, auth = _ctx(request)
        try:
            return get_read_service(c).get_resource_usage(
                GetResourceUsageQuery(task_id=task_id, auth_context=auth)
            ).model_dump(mode="json")
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.post("/tasks/{task_id}/transition")
    def transition_task(task_id: str, body: TransitionTaskHttpRequest, request: Request) -> dict[str, Any]:
        c, auth = _ctx(request)
        try:
            stored = c.store.tasks.get_stored_task(task_id)
            if stored is None:
                raise KeyError(f"Task '{task_id}' not found.")
            ts = datetime.now(timezone.utc)

            def _do_transition() -> dict[str, Any]:
                out = c.workflow_service.apply_task_transition(
                    task_id,
                    body.target_status,
                    TransitionContext(
                        actor_id=auth.actor_id,
                        actor_kind="operator",
                        timestamp=ts,
                        reason=body.reason,
                        execution_evidence=ExecutionEvidence(
                            source="operator",
                            reason=body.reason,
                            confirmed_cancelled=(body.target_status == "CANCELLED"),
                            cancellation_source="operator_kanban" if body.target_status == "CANCELLED" else None,
                        ),
                        correlation_id=f"kanban-{task_id}",
                    ),
                    expected_task_version=stored.version,
                )
                if not out.accepted or out.task is None:
                    raise HTTPException(
                        status_code=409,
                        detail={
                            "error_code": out.error_code or "INVALID_TRANSITION",
                            "message": out.error_message or "Task transition rejected by state machine guard.",
                        },
                    )
                return out.task.model_dump(mode="json")

            return execute_governed_action(
                c,
                auth_context=auth,
                action="kanban.transition",
                resource=f"task:{task_id}",
                task_id=task_id,
                parameters={"target_status": body.target_status, "reason": body.reason},
                risk_summary=f"Kanban transition {task_id} -> {body.target_status}",
                approval_id=body.approval_id,
                action_fn=_do_transition,
                timestamp=ts,
            )
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.post("/tasks/{task_id}/resolve-incident")
    def resolve_task_incident(
        task_id: str,
        body: ResolveTaskIncidentHttpRequest,
        request: Request,
    ) -> dict[str, Any]:
        c, auth = _ctx(request)
        try:
            cmd = ResolveTaskIncidentCommand(
                task_id=task_id,
                reason=body.reason,
                superseded_by_task_id=body.superseded_by_task_id,
                auth_context=auth,
                timestamp=datetime.now(timezone.utc),
            )
            return get_command_service(c).resolve_task_incident(cmd).model_dump(mode="json")
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.post("/tasks/{task_id}/interrupt")
    def interrupt_task(task_id: str, body: InterruptTaskHttpRequest, request: Request) -> dict[str, Any]:
        c, auth = _ctx(request)
        try:
            cmd = RequestInterruptCommand(
                action=body.action,
                task_id=task_id,
                run_id=body.run_id,
                conversation_id=body.conversation_id,
                reason=body.reason,
                approval_id=body.approval_id,
                target_agent_id=body.target_agent_id,
                idempotency_key=body.idempotency_key,
                auth_context=auth,
                timestamp=datetime.now(timezone.utc),
            )
            res_dict = get_command_service(c).request_interrupt(cmd).model_dump(mode="json")
            if (
                body.action == "RESUME"
                and res_dict.get("status") == "CONFIRMED"
                and body.auto_execute
                and background_submitter is not None
            ):
                t = c.store.tasks.get_task(task_id)
                if (
                    t is not None
                    and t.status in {"ASSIGNED", "RUNNING", "QUEUED"}
                    and t.active_run_id is None
                    and not c.coordinator.has_active_run(task_id)
                ):
                    resume_req = PipelineExecutionRequest(
                        task_id=task_id,
                        prompt=t.description or t.title,
                        title=t.title,
                        conversation_id=(
                            body.conversation_id
                            or (
                                t.metadata.get("conversation_id")
                                if isinstance(t.metadata.get("conversation_id"), str)
                                else None
                            )
                        ),
                        project_id=t.project_id,
                        priority=t.priority,
                        auto_plan=False,
                        auth_context=auth,
                        timestamp=datetime.now(timezone.utc),
                    )
                    background_submitter(lambda: c.coordinator.execute_pipeline(resume_req))
            return res_dict
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.get("/runs/{run_id}")
    def get_run(run_id: str, request: Request) -> dict[str, Any]:
        c, auth = _ctx(request)
        try:
            return get_read_service(c).get_run(GetRunQuery(run_id=run_id, auth_context=auth)).model_dump(mode="json")
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.get("/timeline")
    def list_timeline(
        request: Request,
        task_id: str | None = Query(default=None),
        run_id: str | None = Query(default=None),
        actor_id: str | None = Query(default=None),
        event_type: str | None = Query(default=None),
        after_sequence: int = Query(default=0, ge=0),
        limit: int = Query(default=100, ge=1, le=1000),
    ) -> dict[str, Any]:
        c, auth = _ctx(request)
        try:
            return get_read_service(c).list_global_timeline(
                auth,
                task_id=task_id,
                run_id=run_id,
                actor_id=actor_id,
                event_type=event_type,
                after_sequence=after_sequence,
                limit=limit,
            ).model_dump(mode="json")
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.get("/notifications")
    def list_notifications(
        request: Request,
        unread_only: bool = Query(default=False),
        task_id: str | None = Query(default=None),
    ) -> list[dict[str, Any]]:
        c, auth = _ctx(request)
        try:
            return [
                n.model_dump(mode="json")
                for n in get_read_service(c).list_notifications(auth, unread_only=unread_only, task_id=task_id)
            ]
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.post("/notifications/{notification_id}/ack")
    def ack_notification(notification_id: str, request: Request) -> dict[str, Any]:
        c, auth = _ctx(request)
        try:
            get_read_service(c)._authorize_read(auth, "task.read", f"notification:{notification_id}:ack")
            found = c.store.metadata.mark_notification_read(
                notification_id,
                read_by=auth.actor_id,
                read_at=datetime.now(timezone.utc),
            )
            if not found:
                raise KeyError(f"Notification '{notification_id}' not found.")
            return {"notification_id": notification_id, "read": True}
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.get("/action-inbox")
    def list_action_inbox(request: Request) -> list[dict[str, Any]]:
        c, auth = _ctx(request)
        try:
            return [i.model_dump(mode="json") for i in get_read_service(c).list_action_inbox(auth)]
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.get("/approvals")
    def list_approvals(
        request: Request,
        status: str | None = Query(default=None),
        task_id: str | None = Query(default=None),
    ) -> list[dict[str, Any]]:
        c, auth = _ctx(request)
        try:
            return [a.model_dump(mode="json") for a in get_read_service(c).list_approvals(auth, status=status, task_id=task_id)]
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.post("/approvals/{approval_id}/decide")
    def decide_approval(approval_id: str, body: DecideApprovalHttpRequest, request: Request) -> dict[str, Any]:
        c, auth = _ctx(request)
        try:
            ts = datetime.now(timezone.utc)

            def _do_decide() -> dict[str, Any]:
                out = c.approval_service.decide_approval(
                    approval_id,
                    decider=auth,
                    approved=(body.decision == "APPROVED"),
                    reason=body.reason,
                    timestamp=ts,
                    correlation_id=f"api-decide-{approval_id}",
                )
                if body.auto_execute:
                    return _settle_skill_approval_if_applicable(
                        c,
                        decision_record=out,
                        decision=body.decision,
                        reason=body.reason,
                        auth=auth,
                        timestamp=ts,
                    )
                return out.model_dump(mode="json")

            return execute_governed_action(
                c,
                auth_context=auth,
                action="approval.decide",
                resource=f"approval:{approval_id}",
                parameters={"decision": body.decision},
                risk_summary=f"Decide approval {approval_id}",
                action_fn=_do_decide,
                timestamp=ts,
            )
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.get("/departments")
    def list_departments(request: Request) -> list[dict[str, Any]]:
        c, auth = _ctx(request)
        try:
            return [d.model_dump(mode="json") for d in get_read_service(c).list_departments(auth)]
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.get("/agents")
    def list_agents(request: Request) -> list[dict[str, Any]]:
        c, auth = _ctx(request)
        try:
            return [a.model_dump(mode="json") for a in get_read_service(c).list_agents_explorer(auth)]
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.get("/agents/{agent_id}")
    def get_agent_status(agent_id: str, request: Request, task_id: str | None = Query(default=None)) -> dict[str, Any]:
        c, auth = _ctx(request)
        try:
            return get_read_service(c).get_worker_status(
                GetWorkerStatusQuery(agent_id=agent_id, task_id=task_id, auth_context=auth)
            ).model_dump(mode="json")
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.get("/meetings")
    def list_meetings(request: Request, task_id: str | None = Query(default=None)) -> list[dict[str, Any]]:
        c, auth = _ctx(request)
        try:
            return [m.model_dump(mode="json") for m in get_read_service(c).list_meetings(auth, task_id=task_id)]
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.get("/meetings/{meeting_id}")
    def get_meeting_detail(meeting_id: str, request: Request) -> dict[str, Any]:
        c, auth = _ctx(request)
        try:
            return get_read_service(c).get_meeting_detail(meeting_id, auth).model_dump(mode="json")
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.get("/scheduler")
    def get_scheduler(request: Request) -> dict[str, Any]:
        c, auth = _ctx(request)
        try:
            return get_read_service(c).get_scheduler_snapshot(auth).model_dump(mode="json")
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.get("/skills")
    def list_skills(request: Request) -> list[dict[str, Any]]:
        c, auth = _ctx(request)
        try:
            return [s.model_dump(mode="json") for s in get_read_service(c).list_skills(auth)]
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.get("/skills/catalog")
    def list_skill_catalog(
        request: Request,
        q: str | None = Query(default=None),
    ) -> list[dict[str, Any]]:
        c, auth = _ctx(request)
        try:
            from engines.antigravity.skill_bridge import AntigravitySkillBridge

            db_skills = get_read_service(c).list_skills(auth)
            merged: dict[str, dict[str, Any]] = {}
            q_lower = " ".join((q or "").lower().split())
            for item in db_skills:
                row = item.model_dump(mode="json")
                sid = str(row.get("name") or row.get("skill_id") or "").strip()
                if not sid:
                    continue
                desc = str(row.get("summary") or row.get("description") or "")[:220]
                if q_lower and q_lower not in sid.lower() and q_lower not in desc.lower():
                    continue
                merged[sid] = {
                    "id": sid,
                    "name": sid,
                    "description": desc,
                    "source": "library",
                }
            bridge = getattr(c, "skill_bridge", None) or AntigravitySkillBridge()
            for host_sk in bridge.list_available_skills(q or ""):
                sid = host_sk["id"]
                if sid not in merged:
                    merged[sid] = host_sk
            return sorted(merged.values(), key=lambda x: x["id"].lower())
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.get("/flows")
    def list_flows(request: Request, q: str | None = Query(default=None)) -> list[dict[str, Any]]:
        c, auth = _ctx(request)
        try:
            get_read_service(c)._authorize_read(auth, "task.read", "flows:list")
            return [f.model_dump(mode="json") for f in c.flow_library.list_flows(query=q)]
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.get("/flows/{flow_id}")
    def get_flow_detail(flow_id: str, request: Request) -> dict[str, Any]:
        c, auth = _ctx(request)
        try:
            get_read_service(c)._authorize_read(auth, "task.read", f"flows:{flow_id}")
            return c.flow_library.get_flow(flow_id).model_dump(mode="json")
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.post("/flows", status_code=201)
    def create_flow(body: dict[str, Any], request: Request) -> dict[str, Any]:
        c, auth = _ctx(request)
        try:
            from core.runtime.flow_library import FlowStepSpec

            get_read_service(c)._authorize_read(auth, "task.create", "flows:create")
            steps = [FlowStepSpec.model_validate(item) for item in (body.get("steps") or [])]
            out = c.flow_library.create_flow(
                name=str(body.get("name") or ""),
                description=str(body.get("description") or ""),
                steps=steps,
                created_by=auth.actor_id,
                source_task_id=body.get("source_task_id"),
                activate=bool(body.get("activate", True)),
            )
            return out.model_dump(mode="json")
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.post("/tasks/{task_id}/save-flow", status_code=201)
    def save_task_as_flow(task_id: str, body: dict[str, Any], request: Request) -> dict[str, Any]:
        c, auth = _ctx(request)
        try:
            get_read_service(c)._authorize_read(auth, "task.create", f"task:{task_id}:save_flow", task_id=task_id)
            task = c.store.tasks.get_task(task_id)
            if task is None:
                raise KeyError(f"Task '{task_id}' not found.")
            plan = c.store.plans.get_active_plan_for_task(task_id)
            if plan is None:
                raise ValueError(f"Task '{task_id}' has no active plan to save as a Flow.")
            team = c.store.teams.get_active_proposal_for_task(task_id)
            step_agent_map = (
                {sa.step_id: sa.assigned_agent_id for sa in team.proposal.step_assignments if sa.assigned_agent_id}
                if team is not None
                else {}
            )
            agent_info: dict[str, tuple[str, list[str]]] = {}
            for rec in c.agent_registry.list_agents(include_disabled=True):
                agent_info[rec.agent_id] = (rec.manifest.department, list(rec.manifest.capabilities.skills))
            out = c.flow_library.save_flow_from_task(
                task_id=task_id,
                task_title=task.title,
                plan_steps=plan.plan.steps,
                step_agent_map=step_agent_map,
                agent_info_map=agent_info,
                name=body.get("name"),
                description=str(body.get("description") or ""),
                created_by=auth.actor_id,
                activate=bool(body.get("activate", True)),
            )
            return out.model_dump(mode="json")
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.post("/flows/{flow_id}/versions", status_code=201)
    def create_flow_draft_version(flow_id: str, body: dict[str, Any], request: Request) -> dict[str, Any]:
        c, auth = _ctx(request)
        try:
            from core.runtime.flow_library import FlowStepSpec

            get_read_service(c)._authorize_read(auth, "task.create", f"flows:{flow_id}:draft")
            steps = [FlowStepSpec.model_validate(item) for item in (body.get("steps") or [])]
            out = c.flow_library.create_draft_version(
                flow_id=flow_id,
                steps=steps,
                changelog=str(body.get("changelog") or ""),
                created_by=auth.actor_id,
                risk_level=body.get("risk_level", "LOW"),
                metrics=body.get("metrics"),
            )
            return out.model_dump(mode="json")
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.post("/flows/{flow_id}/versions/{version_id}/status")
    def transition_flow_version(flow_id: str, version_id: str, body: dict[str, Any], request: Request) -> dict[str, Any]:
        c, auth = _ctx(request)
        try:
            get_read_service(c)._authorize_read(auth, "task.create", f"flows:{flow_id}:status")
            status = body.get("status")
            if not status:
                raise HTTPException(status_code=422, detail="status is required")
            out = c.flow_library.transition_version_status(
                flow_id=flow_id,
                version_id=version_id,
                target_status=str(status),
                actor_id=auth.actor_id,
                human_approved=bool(body.get("human_approved", False)),
            )
            return out.model_dump(mode="json")
        except HTTPException:
            raise
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.post("/flows/{flow_id}/rollback")
    def rollback_flow_version(flow_id: str, body: dict[str, Any], request: Request) -> dict[str, Any]:
        c, auth = _ctx(request)
        try:
            get_read_service(c)._authorize_read(auth, "task.create", f"flows:{flow_id}:rollback")
            target_version_id = body.get("target_version_id")
            if not target_version_id:
                raise HTTPException(status_code=422, detail="target_version_id is required")
            out = c.flow_library.rollback_version(
                flow_id=flow_id,
                target_version_id=str(target_version_id),
                actor_id=auth.actor_id,
            )
            return out.model_dump(mode="json")
        except HTTPException:
            raise
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.post("/flows/{flow_id}/run", status_code=201)
    def run_saved_flow(flow_id: str, body: dict[str, Any], request: Request) -> dict[str, Any]:
        c, auth = _ctx(request)
        try:
            from core.runtime.pipeline import PipelineStepInput

            detail = c.flow_library.get_flow(flow_id)
            ver = detail.active_version or (detail.versions[0] if detail.versions else None)
            if ver is None:
                raise ValueError(f"Flow '{flow_id}' has no runnable version.")
            extra_input = str(body.get("prompt") or "").strip()
            task_title = str(body.get("title") or "").strip() or f"{detail.flow.name} ({ver.version})"
            prompt_text = (
                f"[Flow: {detail.flow.name} v{ver.version}]\n{extra_input or detail.flow.description}"
            ).strip()
            execute_mode = str(body.get("execute_mode") or "background")
            step_inputs: list[PipelineStepInput] = []
            for st in ver.steps:
                norm_outputs = [
                    re.sub(r"workspace/task_[a-z0-9]+/", "workspace/{task_id}/", p)
                    for p in list(st.expected_outputs)
                ] or [f"workspace/{{task_id}}/outputs/{st.step_id}.md"]
                step_inputs.append(
                    PipelineStepInput(
                        step_id=st.step_id,
                        title=st.title,
                        description=((f"{st.description}\n\n[User Input]: {extra_input}" if extra_input else st.description) or st.title)[:4000],
                        depends_on=list(st.depends_on),
                        required_capabilities=list(st.skills) or ["workspace_artifact_authoring"],
                        expected_outputs=norm_outputs,
                        allowed_write_paths=list(norm_outputs),
                        acceptance_criteria=[f"Complete step {st.title}"],
                        proposed_agent_ids=[st.subagent_id] if st.subagent_id else [],
                    )
                )
            cmd = SubmitTaskCommand(
                prompt=prompt_text,
                title=task_title[:200],
                project_id=body.get("project_id"),
                auto_plan=False,
                orchestration_mode="team" if len(step_inputs) > 1 else "fast",
                auth_context=auth,
                timestamp=datetime.now(timezone.utc),
            )
            if execute_mode == "sync":
                queued = get_command_service(c).submit_task(cmd.model_copy(update={"execute_immediately": False}))
                res = c.coordinator.execute_pipeline(
                    PipelineExecutionRequest(
                        task_id=queued.task_id,
                        prompt=prompt_text,
                        title=task_title[:200],
                        conversation_id=queued.conversation_id,
                        project_id=body.get("project_id"),
                        steps=step_inputs,
                        auto_plan=False,
                        orchestration_mode="team" if len(step_inputs) > 1 else "fast",
                        auth_context=auth,
                        timestamp=datetime.now(timezone.utc),
                    )
                )
                return res.model_dump(mode="json")
            queued = get_command_service(c).submit_task(cmd.model_copy(update={"execute_immediately": False}))
            if execute_mode == "background" and background_submitter is not None:
                req = PipelineExecutionRequest(
                    task_id=queued.task_id,
                    prompt=prompt_text,
                    title=task_title[:200],
                    conversation_id=queued.conversation_id,
                    project_id=body.get("project_id"),
                    steps=step_inputs,
                    auto_plan=False,
                    orchestration_mode="team" if len(step_inputs) > 1 else "fast",
                    auth_context=auth,
                    timestamp=datetime.now(timezone.utc),
                )
                background_submitter(lambda: c.coordinator.execute_pipeline(req))
            return queued.model_dump(mode="json")
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.get("/ledgers")
    def list_learning_ledgers(
        request: Request,
        kind: str | None = Query(default=None),
        limit: int = Query(default=100, ge=1, le=500),
    ) -> list[dict[str, Any]]:
        c, auth = _ctx(request)
        try:
            get_read_service(c)._authorize_read(auth, "task.read", "ledgers:list")
            return [
                e.model_dump(mode="json")
                for e in c.flow_library.list_ledger_entries(ledger_kind=kind, limit=limit)  # type: ignore[arg-type]
            ]
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.post("/ledgers/technical-error", status_code=201)
    def post_technical_error(body: dict[str, Any], request: Request) -> dict[str, Any]:
        c, auth = _ctx(request)
        try:
            get_read_service(c)._authorize_read(auth, "task.create", "ledgers:technical")
            out = c.flow_library.record_technical_error(
                error_tag=str(body.get("error_tag") or ""),
                where_failed=str(body.get("where_failed") or ""),
                root_cause=str(body.get("root_cause") or ""),
                fix_applied=str(body.get("fix_applied") or ""),
                prevention_rule=str(body.get("prevention_rule") or ""),
                actor_id=auth.actor_id,
                task_id=body.get("task_id"),
                flow_id=body.get("flow_id"),
                step_id=body.get("step_id"),
                role_or_skill=str(body.get("role_or_skill") or ""),
            )
            return out.model_dump(mode="json")
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.post("/ledgers/quality-feedback", status_code=201)
    def post_quality_feedback(body: dict[str, Any], request: Request) -> dict[str, Any]:
        c, auth = _ctx(request)
        try:
            get_read_service(c)._authorize_read(auth, "task.create", "ledgers:feedback")
            out = c.flow_library.record_quality_feedback(
                error_tag=str(body.get("error_tag") or ""),
                complaint=str(body.get("complaint") or ""),
                fix_applied=str(body.get("fix_applied") or ""),
                actor_id=auth.actor_id,
                scope=body.get("scope", "skill"),
                role_or_skill=str(body.get("role_or_skill") or ""),
                task_id=body.get("task_id"),
                flow_id=body.get("flow_id"),
            )
            return out.model_dump(mode="json")
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.get("/brain/{project_id}")
    def get_project_brain(project_id: str, request: Request) -> dict[str, Any]:
        c, auth = _ctx(request)
        try:
            get_read_service(c)._authorize_read(auth, "task.read", f"brain:{project_id}")
            key = f"project_brain:{project_id}"
            raw = c.store.metadata.get_app_setting(key) or {}
            val = raw.get("value") if isinstance(raw.get("value"), dict) else {}
            return {
                "project_id": project_id,
                "markdown": val.get("markdown", ""),
                "updated_by": raw.get("updated_by"),
                "updated_at": raw.get("updated_at"),
            }
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.put("/brain/{project_id}")
    def put_project_brain(project_id: str, body: dict[str, Any], request: Request) -> dict[str, Any]:
        c, auth = _ctx(request)
        try:
            get_read_service(c)._authorize_read(auth, "task.create", f"brain:{project_id}:write")
            md = str(body.get("markdown") or "")[:32000]
            ts = datetime.now(timezone.utc)
            key = f"project_brain:{project_id}"
            saved = c.store.metadata.upsert_app_setting(
                key,
                {"markdown": md},
                updated_by=auth.actor_id,
                updated_at=ts,
            )
            return {
                "project_id": project_id,
                "markdown": saved["value"].get("markdown", md),
                "updated_by": saved.get("updated_by"),
                "updated_at": saved.get("updated_at"),
            }
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    def _worktree_manager(c: Any) -> Any:
        from tools.code.worktree import GitWorktreeManager

        repo_override = os.getenv("AI_VILLAGE_SELF_HEAL_REPO_ROOT")
        repo_root = Path(repo_override).resolve() if repo_override else Path(__file__).resolve().parents[1]
        return GitWorktreeManager(repo_root=repo_root, worktrees_root=c.config.runtime_dir / "worktrees")

    @router.post("/self-heal/worktrees", status_code=201)
    def create_self_heal_worktree(body: CreateWorktreeHttpRequest, request: Request) -> dict[str, Any]:
        c, auth = _ctx(request)
        try:
            get_read_service(c)._authorize_read(auth, "task.create", f"worktree:{body.task_id}:{body.step_id}")
            mgr = _worktree_manager(c)
            sess = mgr.create_worktree(
                body.task_id,
                body.step_id,
                base_ref=body.base_ref,
                require_clean=body.require_clean,
            )
            return sess.model_dump(mode="json")
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.get("/self-heal/worktrees/{task_id}/{step_id}/audit")
    def audit_self_heal_worktree(task_id: str, step_id: str, request: Request) -> dict[str, Any]:
        c, auth = _ctx(request)
        try:
            get_read_service(c)._authorize_read(auth, "git.read", f"worktree:{task_id}:{step_id}")
            mgr = _worktree_manager(c)
            sess = mgr._session_for(task_id, step_id)
            return mgr.inspect_diff(sess).model_dump(mode="json")
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.post("/self-heal/worktrees/{task_id}/{step_id}/merge")
    def merge_self_heal_worktree(
        task_id: str,
        step_id: str,
        body: MergeWorktreeHttpRequest,
        request: Request,
    ) -> dict[str, Any]:
        c, auth = _ctx(request)
        try:
            mgr = _worktree_manager(c)
            sess = mgr._session_for(task_id, step_id)
            audit = mgr.inspect_diff(sess)
            if audit.violations:
                raise HTTPException(
                    status_code=403,
                    detail={
                        "error_code": "GOVERNANCE_DENIED",
                        "violations": audit.violations,
                        "message": "; ".join(audit.violations),
                    },
                )

            def _do_verify_and_merge() -> dict[str, Any]:
                report = mgr.verify_worktree(
                    sess,
                    pytest_targets=body.pytest_targets,
                    run_ui_build=body.run_ui_build,
                )
                if not report.passed:
                    raise HTTPException(
                        status_code=422,
                        detail={
                            "error_code": "WORKTREE_VERIFICATION_FAILED",
                            "message": report.detail,
                            "verification": report.model_dump(mode="json"),
                        },
                    )
                try:
                    merged = mgr.merge_worktree(sess, commit_message=body.commit_message)
                except RuntimeError as merr:
                    if str(merr).startswith("MERGE_CONFLICT:"):
                        raise HTTPException(
                            status_code=409,
                            detail={"error_code": "MERGE_CONFLICT", "message": str(merr)},
                        ) from merr
                    raise
                return {
                    "verification": report.model_dump(mode="json"),
                    "merge": merged.model_dump(mode="json"),
                }

            return execute_governed_action(
                c,
                auth_context=auth,
                action="code.merge_worktree",
                resource=f"worktree:{task_id}:{step_id}",
                parameters={
                    "task_id": task_id,
                    "step_id": step_id,
                    "patch_sha256": audit.patch_sha256,
                    "changed_files": audit.changed_files,
                },
                risk_summary=f"Verify and merge self-heal worktree '{task_id}/{step_id}'",
                approval_id=body.approval_id,
                action_fn=_do_verify_and_merge,
            )
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    @router.delete("/self-heal/worktrees/{task_id}/{step_id}")
    def delete_self_heal_worktree(task_id: str, step_id: str, request: Request) -> dict[str, Any]:
        c, auth = _ctx(request)
        try:
            get_read_service(c)._authorize_read(auth, "task.create", f"worktree:{task_id}:{step_id}")
            mgr = _worktree_manager(c)
            sess = mgr._session_for(task_id, step_id)
            removed = mgr.remove_worktree(sess, force=True, delete_branch=True)
            return {"removed": removed, "task_id": task_id, "step_id": step_id}
        except Exception as exc:
            raise map_domain_exception(exc) from exc

    return router
