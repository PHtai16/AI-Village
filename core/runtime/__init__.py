"""Phase 03.3 + Phase 11.5 Runtime Contract exports (PEP 562 lazy loading avoids cycles)."""

from __future__ import annotations

import importlib
from typing import TYPE_CHECKING, Any

from core.runtime.application import AgentWorkflowRunner, execute_agent_workflow
from core.runtime.contract import (
    AgentRuntime,
    AgentRuntimeArtifactRef,
    AgentRuntimeError,
    AgentRuntimeEvent,
    AgentRuntimeInfo,
    AgentRuntimeRequest,
    AgentRuntimeResult,
    AgentRuntimeTelemetry,
    ArtifactAcceptanceSpec,
    ExecutionRouting,
    WorkspaceScope,
)
from core.runtime.custom_runtime import CustomAgentRuntime

if TYPE_CHECKING:
    from core.runtime.application_services import ApplicationCommandService, ApplicationReadService
    from core.runtime.container_contracts import (
        ApplicationConfig,
        ConnectionHealthReport,
        ConnectionPersistencePort,
        StartupRecoveryReport,
    )
    from core.runtime.contracts_app import (
        ArtifactDetailDTO,
        GetArtifactQuery,
        GetProcessHandoffStatusQuery,
        GetQaResultQuery,
        GetResourceUsageQuery,
        GetRunQuery,
        GetTaskQuery,
        GetTaskTimelineQuery,
        GetWorkerStatusQuery,
        ListTasksQuery,
        ProcessHandoffItemDTO,
        ProcessHandoffStatusDTO,
        QaEvidenceItemDTO,
        QaResultDTO,
        RequestInterruptCommand,
        RequestInterruptResponse,
        ResourceLedgerItemDTO,
        ResourceUsageDTO,
        RunDetailDTO,
        RunLeaseSummaryDTO,
        SubmitTaskCommand,
        SubmitTaskResponse,
        TaskDetailDTO,
        TaskListPageDTO,
        TaskSummaryDTO,
        TaskTimelineDTO,
        WorkerStatusDTO,
    )
    from core.runtime.coordinator import ApplicationCoordinator
    from core.runtime.error_policy import (
        ErrorCategory,
        ErrorClassification,
        classify_runtime_error,
        compute_canonical_fingerprint,
    )
    from core.runtime.pipeline import (
        CoordinatorOwnedHandle,
        InterruptActionKind,
        InterruptCommandRequest,
        InterruptCommandResult,
        PipelineExecutionRequest,
        PipelineExecutionResult,
        PipelineStepInput,
        PipelineStepSummary,
    )
    from core.runtime.process_reconciler import (
        ProcessLearningReconciler,
        ProcessReconciliationItem,
        ProcessReconciliationReport,
    )
    from core.runtime.recovery import StartupRecoveryService
    from core.runtime.unified_runtime import UnifiedAgentRuntime

_LAZY_EXPORTS: dict[str, tuple[str, str]] = {
    "ApplicationCommandService": ("core.runtime.application_services", "ApplicationCommandService"),
    "ApplicationReadService": ("core.runtime.application_services", "ApplicationReadService"),
    "ApplicationConfig": ("core.runtime.container_contracts", "ApplicationConfig"),
    "ConnectionHealthReport": ("core.runtime.container_contracts", "ConnectionHealthReport"),
    "ConnectionPersistencePort": ("core.runtime.container_contracts", "ConnectionPersistencePort"),
    "StartupRecoveryReport": ("core.runtime.container_contracts", "StartupRecoveryReport"),
    "ArtifactDetailDTO": ("core.runtime.contracts_app", "ArtifactDetailDTO"),
    "GetArtifactQuery": ("core.runtime.contracts_app", "GetArtifactQuery"),
    "GetProcessHandoffStatusQuery": ("core.runtime.contracts_app", "GetProcessHandoffStatusQuery"),
    "GetQaResultQuery": ("core.runtime.contracts_app", "GetQaResultQuery"),
    "GetResourceUsageQuery": ("core.runtime.contracts_app", "GetResourceUsageQuery"),
    "GetRunQuery": ("core.runtime.contracts_app", "GetRunQuery"),
    "GetTaskQuery": ("core.runtime.contracts_app", "GetTaskQuery"),
    "GetTaskTimelineQuery": ("core.runtime.contracts_app", "GetTaskTimelineQuery"),
    "GetWorkerStatusQuery": ("core.runtime.contracts_app", "GetWorkerStatusQuery"),
    "ListTasksQuery": ("core.runtime.contracts_app", "ListTasksQuery"),
    "ProcessHandoffItemDTO": ("core.runtime.contracts_app", "ProcessHandoffItemDTO"),
    "ProcessHandoffStatusDTO": ("core.runtime.contracts_app", "ProcessHandoffStatusDTO"),
    "QaEvidenceItemDTO": ("core.runtime.contracts_app", "QaEvidenceItemDTO"),
    "QaResultDTO": ("core.runtime.contracts_app", "QaResultDTO"),
    "RequestInterruptCommand": ("core.runtime.contracts_app", "RequestInterruptCommand"),
    "RequestInterruptResponse": ("core.runtime.contracts_app", "RequestInterruptResponse"),
    "ResourceLedgerItemDTO": ("core.runtime.contracts_app", "ResourceLedgerItemDTO"),
    "ResourceUsageDTO": ("core.runtime.contracts_app", "ResourceUsageDTO"),
    "RunDetailDTO": ("core.runtime.contracts_app", "RunDetailDTO"),
    "RunLeaseSummaryDTO": ("core.runtime.contracts_app", "RunLeaseSummaryDTO"),
    "SubmitTaskCommand": ("core.runtime.contracts_app", "SubmitTaskCommand"),
    "SubmitTaskResponse": ("core.runtime.contracts_app", "SubmitTaskResponse"),
    "TaskDetailDTO": ("core.runtime.contracts_app", "TaskDetailDTO"),
    "TaskListPageDTO": ("core.runtime.contracts_app", "TaskListPageDTO"),
    "TaskSummaryDTO": ("core.runtime.contracts_app", "TaskSummaryDTO"),
    "TaskTimelineDTO": ("core.runtime.contracts_app", "TaskTimelineDTO"),
    "WorkerStatusDTO": ("core.runtime.contracts_app", "WorkerStatusDTO"),
    "ApplicationCoordinator": ("core.runtime.coordinator", "ApplicationCoordinator"),
    "ErrorCategory": ("core.runtime.error_policy", "ErrorCategory"),
    "ErrorClassification": ("core.runtime.error_policy", "ErrorClassification"),
    "classify_runtime_error": ("core.runtime.error_policy", "classify_runtime_error"),
    "compute_canonical_fingerprint": ("core.runtime.error_policy", "compute_canonical_fingerprint"),
    "CoordinatorOwnedHandle": ("core.runtime.pipeline", "CoordinatorOwnedHandle"),
    "InterruptActionKind": ("core.runtime.pipeline", "InterruptActionKind"),
    "InterruptCommandRequest": ("core.runtime.pipeline", "InterruptCommandRequest"),
    "InterruptCommandResult": ("core.runtime.pipeline", "InterruptCommandResult"),
    "PipelineExecutionRequest": ("core.runtime.pipeline", "PipelineExecutionRequest"),
    "PipelineExecutionResult": ("core.runtime.pipeline", "PipelineExecutionResult"),
    "PipelineStepInput": ("core.runtime.pipeline", "PipelineStepInput"),
    "PipelineStepSummary": ("core.runtime.pipeline", "PipelineStepSummary"),
    "ProcessLearningReconciler": ("core.runtime.process_reconciler", "ProcessLearningReconciler"),
    "ProcessReconciliationItem": ("core.runtime.process_reconciler", "ProcessReconciliationItem"),
    "ProcessReconciliationReport": ("core.runtime.process_reconciler", "ProcessReconciliationReport"),
    "StartupRecoveryService": ("core.runtime.recovery", "StartupRecoveryService"),
    "UnifiedAgentRuntime": ("core.runtime.unified_runtime", "UnifiedAgentRuntime"),
}


def __getattr__(name: str) -> Any:
    """Lazily resolve Phase 11.5 runtime exports without inducing core package import cycles."""
    target = _LAZY_EXPORTS.get(name)
    if target is None:
        raise AttributeError(f"module 'core.runtime' has no attribute {name!r}")
    module_name, attr_name = target
    mod = importlib.import_module(module_name)
    val = getattr(mod, attr_name)
    globals()[name] = val
    return val


__all__ = [
    "AgentRuntime",
    "AgentRuntimeArtifactRef",
    "AgentRuntimeError",
    "AgentRuntimeEvent",
    "AgentRuntimeInfo",
    "AgentRuntimeRequest",
    "AgentRuntimeResult",
    "AgentRuntimeTelemetry",
    "AgentWorkflowRunner",
    "ArtifactAcceptanceSpec",
    "CustomAgentRuntime",
    "ExecutionRouting",
    "WorkspaceScope",
    "execute_agent_workflow",
    *_LAZY_EXPORTS.keys(),
]
