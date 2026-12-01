"""Phase 11.5 / 11.5-B Unified ``AgentRuntime`` backed by ``ApplicationCoordinator``."""

from __future__ import annotations

from datetime import datetime, timezone
import logging
from typing import Any, Callable

from core.contracts.run import RunTelemetryRef
from core.governance.models import TrustedAuthContext
from core.runtime.contract import (
    AgentRuntimeArtifactRef,
    AgentRuntimeError,
    AgentRuntimeEvent,
    AgentRuntimeInfo,
    AgentRuntimeRequest,
    AgentRuntimeResult,
    AgentRuntimeTelemetry,
)
from core.runtime.coordinator import ApplicationCoordinator
from core.runtime.pipeline import (
    InterruptCommandRequest,
    InterruptCommandResult,
    PipelineExecutionRequest,
    PipelineExecutionResult,
)
from engines.verification import EngineArtifactVerificationResult

logger = logging.getLogger(__name__)


def _map_pipeline_telemetry(tel: RunTelemetryRef | None, duration_ms: int) -> AgentRuntimeTelemetry:
    """Convert ``RunTelemetryRef`` into ``AgentRuntimeTelemetry`` preserving None strictly."""
    if tel is None:
        return AgentRuntimeTelemetry(
            total_duration_ms=duration_ms,
            provider_duration_ms=0,
            engine_call_count=0,
            input_tokens=None,
            output_tokens=None,
            thinking_tokens=None,
            cached_tokens=None,
            total_tokens=None,
            estimated_cost_usd=None,
            actual_cost_usd=None,
            telemetry_status="UNAVAILABLE_FROM_PROVIDER",
            telemetry_source="unavailable",
        )
    status = "VERIFIED_MEASURED" if tel.telemetry_status == "VERIFIED_MEASURED" else "UNAVAILABLE_FROM_PROVIDER"
    source = (
        tel.telemetry_source
        if tel.telemetry_source in {"provider_cli", "provider_api", "unavailable"}
        else "unavailable"
    )
    return AgentRuntimeTelemetry(
        total_duration_ms=tel.total_duration_ms if tel.total_duration_ms is not None else duration_ms,
        provider_duration_ms=tel.provider_duration_ms if tel.provider_duration_ms is not None else 0,
        engine_call_count=tel.engine_call_count if tel.engine_call_count is not None else 0,
        input_tokens=tel.input_tokens,
        output_tokens=tel.output_tokens,
        thinking_tokens=tel.thinking_tokens,
        cached_tokens=tel.cached_tokens,
        total_tokens=tel.total_tokens,
        estimated_cost_usd=tel.estimated_cost_usd,
        actual_cost_usd=tel.actual_cost_usd,
        telemetry_status=status,  # type: ignore[arg-type]
        telemetry_source=source,  # type: ignore[arg-type]
    )


class UnifiedAgentRuntime:
    """Production ``AgentRuntime`` delegating end-to-end execution to ``ApplicationCoordinator``."""

    def __init__(
        self,
        *,
        coordinator: ApplicationCoordinator,
        auth_context: TrustedAuthContext | None = None,
        verifier_auth_context: TrustedAuthContext | None = None,
        runtime_id: str = "ai_village.unified_v1",
    ) -> None:
        """Bind Unified Runtime to ``ApplicationCoordinator`` without global state."""
        self._coordinator = coordinator
        self._default_auth = auth_context or TrustedAuthContext(
            actor_id="core.master",
            actor_kind="master_agent",
            auth_source="application_boundary",
            authenticated=True,
        )
        self._verifier_auth = verifier_auth_context or TrustedAuthContext(
            actor_id="qa.verifier",
            actor_kind="trusted_verifier",
            auth_source="application_boundary",
            authenticated=True,
        )
        self._runtime_id = runtime_id

    def get_runtime_info(self) -> AgentRuntimeInfo:
        """Report truthful Unified Runtime metadata including verified workflow cancellation."""
        return AgentRuntimeInfo(
            runtime_id=self._runtime_id,
            runtime_kind="custom_orchestrator",
            version="11.5.0",
            supports_streaming_events=True,
            supports_independent_qa=True,
            supports_workflow_cancellation=True,
            cancellation_boundary_note=(
                "Workflow-level Task/Run cancellation wired through ApplicationCoordinator -> "
                "InterruptRoutingService -> WorkflowLifecycleController -> WorkerSessionLifecycleService."
            ),
        )

    def execute(
        self,
        request: AgentRuntimeRequest,
        *,
        on_event: Callable[[AgentRuntimeEvent], None] | None = None,
    ) -> AgentRuntimeResult:
        """Execute ``AgentRuntimeRequest`` through the durable 20-step coordinator pipeline."""
        started_at = datetime.now(timezone.utc)
        expected_rel = request.acceptance.expected_relpath
        task_id_meta = request.metadata.get("task_id") if isinstance(request.metadata, dict) else None
        task_id_val = str(task_id_meta) if isinstance(task_id_meta, str) and task_id_meta.startswith("task_") else None

        required_outputs = [expected_rel] if expected_rel else []
        provider_id = request.routing.provider_id or "antigravity"
        connection_id = request.routing.connection_id or self._coordinator._config.default_connection_id

        pipeline_req = PipelineExecutionRequest(
            invocation_id=request.invocation_id,
            task_id=task_id_val,
            prompt=request.user_objective,
            auth_context=self._default_auth,
            verifier_auth_context=self._verifier_auth,
            provider_id=provider_id,
            connection_id=connection_id,
            model_id=request.routing.model_id,
            data_residency_policy=request.routing.data_residency,
            required_outputs=required_outputs,
            timeout_seconds=float(request.timeout_seconds),
            timestamp=started_at,
        )

        if on_event is not None:
            on_event(
                AgentRuntimeEvent(
                    sequence_number=1,
                    timestamp=started_at,
                    event_type="runtime_started",
                    actor_id="core.master",
                    actor_role="orchestrator",
                    message=f"Starting unified pipeline invocation '{request.invocation_id}'.",
                )
            )

        try:
            res: PipelineExecutionResult = self._coordinator.execute_pipeline(pipeline_req)
        except Exception as exc:
            finished_at = datetime.now(timezone.utc)
            elapsed_ms = max(0, int((finished_at - started_at).total_seconds() * 1000))
            logger.exception("UnifiedAgentRuntime failed invocation=%s", request.invocation_id)
            return AgentRuntimeResult(
                runtime_id=self._runtime_id,
                invocation_id=request.invocation_id,
                correlation_id=f"corr-{request.invocation_id}",
                status="FAILED",
                technical_execution_succeeded=False,
                business_verified=False,
                telemetry=_map_pipeline_telemetry(None, elapsed_ms),
                error=AgentRuntimeError(
                    error_code="RUNTIME_PIPELINE_ERROR",
                    stage="unified_runtime",
                    message=str(exc),
                ),
                started_at=started_at,
                finished_at=finished_at,
                duration_ms=elapsed_ms,
            )

        finished_at = datetime.now(timezone.utc)
        elapsed_ms = max(0, int((finished_at - started_at).total_seconds() * 1000))
        telemetry = _map_pipeline_telemetry(res.telemetry, elapsed_ms)

        actors = ["core.master"]
        for step in res.step_results:
            if step.agent_id not in actors:
                actors.append(step.agent_id)

        artifact_ref: AgentRuntimeArtifactRef | None = None
        if res.artifact_ids:
            art = self._coordinator._metadata.get_artifact(res.artifact_ids[0])
            if art is not None:
                ws_path = self._coordinator._config.workspace_root / art.relative_path
                artifact_ref = AgentRuntimeArtifactRef(
                    artifact_relpath=art.relative_path,
                    artifact_abs_path=str(ws_path) if ws_path.is_file() else None,
                    exists_on_disk=ws_path.is_file(),
                    sha256=art.sha256,
                    size_bytes=art.size_bytes,
                    qa_status=art.verification_status,
                )

        qa_verdict: EngineArtifactVerificationResult | None = None
        if res.qa_status in {"VERIFIED_PASS", "VERIFIED_FAIL"}:
            qa_verdict = EngineArtifactVerificationResult(
                status="VERIFIED_PASS" if res.qa_status == "VERIFIED_PASS" else "VERIFIED_FAIL",
                business_verified=(res.qa_status == "VERIFIED_PASS"),
                reason=(
                    f"Independent QA verdict {res.qa_status} (evidence={res.evidence_id})."
                    if res.evidence_id
                    else f"QA verdict {res.qa_status}."
                ),
                artifact_relpath=artifact_ref.artifact_relpath if artifact_ref else expected_rel,
                expected_sha256=artifact_ref.sha256 if artifact_ref else None,
                actual_sha256=artifact_ref.sha256 if artifact_ref else None,
                verified_by=self._verifier_auth.actor_id,
            )

        if res.task_status == "COMPLETED" and res.qa_status == "VERIFIED_PASS":
            runtime_status = "DELIVERED"
            tech_ok = True
            biz_ok = True
        elif res.qa_status == "VERIFIED_FAIL":
            runtime_status = "REJECTED_BY_QA"
            tech_ok = True
            biz_ok = False
        elif res.task_status in {"BLOCKED", "WAITING_APPROVAL", "WAITING_INPUT"}:
            runtime_status = "BLOCKED"
            tech_ok = False
            biz_ok = False
        else:
            runtime_status = "FAILED"
            tech_ok = False
            biz_ok = False

        err_obj = (
            AgentRuntimeError(
                error_code=res.error_code or "EXECUTION_FAILED",
                stage="unified_pipeline",
                message=res.error_message or f"Task ended with status '{res.task_status}'.",
                details={"task_id": res.task_id, "run_id": res.run_id},
            )
            if runtime_status != "DELIVERED"
            else None
        )

        if on_event is not None:
            on_event(
                AgentRuntimeEvent(
                    sequence_number=2,
                    timestamp=finished_at,
                    event_type="runtime_completed" if runtime_status == "DELIVERED" else "runtime_failed",
                    actor_id="core.master",
                    actor_role="orchestrator",
                    message=f"Pipeline finished with task_status={res.task_status} qa_status={res.qa_status}.",
                )
            )

        return AgentRuntimeResult(
            runtime_id=self._runtime_id,
            invocation_id=request.invocation_id,
            correlation_id=res.correlation_id,
            status=runtime_status,  # type: ignore[arg-type]
            technical_execution_succeeded=tech_ok,
            business_verified=biz_ok,
            actors_executed=actors,
            worker_session_id=res.step_results[-1].session_id if res.step_results else None,
            artifact=artifact_ref,
            qa_verification=qa_verdict,
            final_summary=res.response_text,
            telemetry=telemetry,
            error=err_obj,
            started_at=started_at,
            finished_at=finished_at,
            duration_ms=elapsed_ms,
        )

    def request_cancel(
        self,
        *,
        task_id: str,
        run_id: str | None = None,
        reason: str = "Workflow cancellation requested via UnifiedAgentRuntime.",
        auth_context: TrustedAuthContext | None = None,
        timestamp: datetime | None = None,
    ) -> InterruptCommandResult:
        """Delegate workflow cancellation directly through Coordinator & Lifecycle Controller."""
        return self._coordinator.request_interrupt(
            InterruptCommandRequest(
                action="CANCEL",
                task_id=task_id,
                run_id=run_id,
                reason=reason,
                auth_context=auth_context or self._default_auth,
                timestamp=timestamp or datetime.now(timezone.utc),
            )
        )


__all__ = ["UnifiedAgentRuntime"]
