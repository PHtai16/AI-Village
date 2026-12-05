"""Phase 12 / P12.01 Mission Control HTTP routes for Overview, Chat, Tasks, Agents, Meetings, and Approvals."""

from __future__ import annotations

from datetime import datetime, timezone
import logging
from typing import Any, Callable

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
    DecideApprovalHttpRequest,
    InterruptTaskHttpRequest,
    SubmitTaskHttpRequest,
    TransitionTaskHttpRequest,
)
from core.contracts.references import ProjectRef
from core.contracts.identifiers import new_project_id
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
    SubmitTaskCommand,
)
from core.runtime.pipeline import PipelineExecutionRequest
from core.tasks.transitions import ExecutionEvidence, TransitionContext

logger = logging.getLogger(__name__)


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

    def _run_submit_and_maybe_bg(c: Any, auth: Any, cmd: SubmitTaskCommand, execute_mode: str) -> dict[str, Any]:
        if execute_mode == "sync":
            sync_cmd = cmd.model_copy(update={"execute_immediately": True})
            return get_command_service(c).submit_task(sync_cmd).model_dump(mode="json")

        queued_res = get_command_service(c).submit_task(cmd.model_copy(update={"execute_immediately": False}))
        if execute_mode == "background":
            req = PipelineExecutionRequest(
                task_id=queued_res.task_id,
                prompt=cmd.prompt,
                title=cmd.title,
                conversation_id=queued_res.conversation_id,
                project_id=cmd.project_id,
                priority=cmd.priority,
                acceptance_criteria=cmd.acceptance_criteria,
                input_references=cmd.input_references,
                auto_plan=cmd.auto_plan,
                orchestration_mode=cmd.orchestration_mode,
                auth_context=auth,
                timestamp=datetime.now(timezone.utc),
            )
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
            return _run_submit_and_maybe_bg(c, auth, cmd, body.execute_mode)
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
            return _run_submit_and_maybe_bg(c, auth, cmd, body.execute_mode)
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
            return get_command_service(c).request_interrupt(cmd).model_dump(mode="json")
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

    return router
