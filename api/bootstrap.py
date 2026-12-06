"""Phase 11.5 / 11.5-A Concrete Application Composition Root outside ``core/``."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
import logging
from pathlib import Path
from typing import Any, Sequence

from core.agents.loader import load_agent_manifest_file, load_department_manifests
from core.agents.manifest import AgentManifest
from core.agents.registry import AgentRegistryService
from core.departments.interrupts import InterruptRoutingService
from core.departments.process import ProcessDepartmentService
from core.departments.qa import QaDepartmentService
from core.departments.reception import ReceptionDepartmentService
from core.departments.resources import ResourcesDepartmentService
from core.departments.vault import VaultDepartmentService
from core.governance.approvals import ApprovalService
from core.governance.evaluator import PolicyEvaluator, build_default_policy_rules
from core.governance.manager import PermissionManager
from core.governance.models import TrustedAuthContext
from core.learning.capabilities import CapabilityRegistryService
from core.learning.campaigns import LearningCampaignService
from core.learning.experience import ExperienceCaptureService
from core.learning.skill_factory import SkillFactoryOrchestrator
from core.learning.task_generator import AutonomousTaskGenerator
from core.optimization.cleanup import PostTaskCleanupService
from core.optimization.scheduler import ExecutionSchedulerService
from core.orchestration.delivery import CollaborationDeliveryService
from core.orchestration.handoff import WorkerHandoffService
from core.orchestration.meetings import MeetingCoordinatorService
from core.orchestration.planning import MasterPlanningService
from core.orchestration.team_builder import DynamicTeamBuilderService
from core.orchestration.worker_sessions import WorkerSessionLifecycleService
from core.runtime.application_services import ApplicationCommandService, ApplicationReadService
from core.runtime.container_contracts import ApplicationConfig, StartupRecoveryReport
from core.runtime.coordinator import ApplicationCoordinator
from core.runtime.flow_library import FlowLibraryService
from core.runtime.process_reconciler import ProcessLearningReconciler
from core.runtime.recovery import StartupRecoveryService
from core.runtime.unified_runtime import UnifiedAgentRuntime
from core.skills.service import SkillLifecycleService
from core.tasks.lifecycle import WorkflowLifecycleController
from core.tools.registry import ToolRegistry
from core.tools.runtime import ToolRuntime
from engines.antigravity.skill_bridge import AntigravitySkillBridge, load_r1_specialist_manifests
from engines.connections import CredentialResolver, EngineConnectionRef, EnvCredentialResolver
from engines.contract import EngineAdapter
from engines.provider_manager import ProviderManagementService
from engines.providers.antigravity import AntigravityEngineAdapter
from engines.providers.gemini import GoogleGeminiAdapter
from engines.providers.http_adapters import build_default_http_adapters
from engines.registry import EngineRegistry
from storage.artifacts import ArtifactVaultService
from storage.db import (
    apply_migrations,
    get_latest_migration_version,
    get_schema_version,
    sqlite_connection,
    verify_schema_compatibility,
)
from storage.knowledge import EvidenceAndKnowledgeService
from storage.repositories import (
    ManagedTempCleanupExecutor,
    PersistentWorkflowService,
    SQLiteLifecyclePersistenceAdapter,
    SQLiteRepositoryStore,
)
from tools.office.deliverable_renderer import render_deliverable_bytes
from tools.registry_bootstrap import register_phase07_tools

logger = logging.getLogger(__name__)
REPO_ROOT = Path(__file__).resolve().parents[1]


def resolve_dotenv_path(config: ApplicationConfig) -> Path:
    """Resolve the active ``.env`` file path while isolating non-repo test containers."""
    try:
        if config.runtime_dir.resolve() == (REPO_ROOT / ".runtime").resolve():
            return (REPO_ROOT / ".env").resolve()
    except OSError:
        pass
    return (config.runtime_dir / ".env").resolve()


@dataclass(frozen=True)
class ApplicationOverrides:
    """Explicit test/environment dependency overrides without touching global state."""

    engine_registry: EngineRegistry | None = None
    credential_resolver: CredentialResolver | None = None
    tool_runtime: ToolRuntime | None = None
    extra_adapters: Sequence[EngineAdapter] = ()
    default_connections: Sequence[EngineConnectionRef] | None = None
    retrospective_compiler_on_cleanup: bool = False
    run_process_reconciler_on_startup: bool = False
    command_runner: Any | None = None
    http_fetcher: Any | None = None
    search_backend: Any | None = None
    allow_private_urls_for_test: bool = False
    agent_ids_bootstrap: Sequence[str] = field(default_factory=tuple)


@dataclass
class ApplicationContainer:
    """Isolated runtime container owning one ``SQLiteRepositoryStore`` and wired services."""

    config: ApplicationConfig
    store: SQLiteRepositoryStore
    schema_version: int
    workflow_service: PersistentWorkflowService
    lifecycle_controller: WorkflowLifecycleController
    approval_service: ApprovalService
    permission_manager: PermissionManager
    artifact_vault: ArtifactVaultService
    evidence_vault: EvidenceAndKnowledgeService
    tool_registry: ToolRegistry
    tool_runtime: ToolRuntime
    engine_registry: EngineRegistry
    provider_manager: ProviderManagementService
    agent_registry: AgentRegistryService
    reception_service: ReceptionDepartmentService
    interrupt_service: InterruptRoutingService
    planning_service: MasterPlanningService
    team_builder: DynamicTeamBuilderService
    worker_sessions: WorkerSessionLifecycleService
    handoff_service: WorkerHandoffService
    meeting_coordinator: MeetingCoordinatorService
    collaboration_delivery: CollaborationDeliveryService
    scheduler_service: ExecutionSchedulerService
    resources_service: ResourcesDepartmentService
    qa_service: QaDepartmentService
    vault_service: VaultDepartmentService
    process_service: ProcessDepartmentService
    cleanup_service: PostTaskCleanupService
    skill_service: SkillLifecycleService
    skill_factory: SkillFactoryOrchestrator
    task_generator: AutonomousTaskGenerator
    skill_bridge: AntigravitySkillBridge
    flow_library: FlowLibraryService
    process_reconciler: ProcessLearningReconciler
    capability_registry: CapabilityRegistryService
    experience_capture: ExperienceCaptureService
    learning_campaigns: LearningCampaignService
    startup_recovery: StartupRecoveryService
    coordinator: ApplicationCoordinator
    unified_runtime: UnifiedAgentRuntime
    command_service: ApplicationCommandService
    read_service: ApplicationReadService
    startup_recovery_report: StartupRecoveryReport | None = None
    department_manifests: dict[str, Any] = field(default_factory=dict)

    def close(self) -> None:
        """Close underlying SQLite pooled connections cleanly."""
        shutdown_application(self)


def _bootstrap_auth(actor_id: str = "operator.bootstrap") -> TrustedAuthContext:
    return TrustedAuthContext(
        actor_id=actor_id,
        actor_kind="human_operator",
        auth_source="application_boundary",
        authenticated=True,
        allowed_actions=["*"],
        allowed_tools=["*"],
    )


def _ensure_directories(config: ApplicationConfig) -> None:
    config.db_path.parent.mkdir(parents=True, exist_ok=True)
    config.workspace_root.mkdir(parents=True, exist_ok=True)
    config.output_root.mkdir(parents=True, exist_ok=True)
    (config.output_root / "vault").mkdir(parents=True, exist_ok=True)
    config.managed_temp_root.mkdir(parents=True, exist_ok=True)
    config.runtime_dir.mkdir(parents=True, exist_ok=True)


def _prepare_schema(config: ApplicationConfig) -> int:
    with sqlite_connection(config.db_path) as conn:
        if config.auto_migrate:
            res = apply_migrations(conn)
            return res.current_version
        latest = get_latest_migration_version()
        current = get_schema_version(conn)
        verify_schema_compatibility(conn, expected_version=latest)
        if current < latest:
            raise RuntimeError(
                f"Database schema version {current} is behind expected {latest} with auto_migrate=False."
            )
        return current


def build_application_container(
    config: ApplicationConfig,
    *,
    overrides: ApplicationOverrides | None = None,
    now: datetime | None = None,
) -> ApplicationContainer:
    """Assemble the full backend runtime with one ``SQLiteRepositoryStore`` and zero globals."""
    boot_ts = now or datetime.now(timezone.utc)
    ovr = overrides or ApplicationOverrides()
    _ensure_directories(config)
    schema_version = _prepare_schema(config)

    store = SQLiteRepositoryStore(config.db_path)
    workflow_service = PersistentWorkflowService(store)
    lifecycle_adapter = SQLiteLifecyclePersistenceAdapter(store)
    lifecycle_controller = WorkflowLifecycleController(lifecycle_adapter)

    approval_service = ApprovalService(repository=store.approvals, journal=store.events)
    evaluator = PolicyEvaluator(rules=build_default_policy_rules())
    permission_manager = PermissionManager(
        evaluator=evaluator,
        journal=store.events,
        approval_service=approval_service,
    )

    artifact_vault = ArtifactVaultService(
        store=store,
        vault_root=config.output_root / "vault",
        permission_manager=permission_manager,
        journal=store.events,
    )
    evidence_vault = EvidenceAndKnowledgeService(
        store=store,
        permission_manager=permission_manager,
        journal=store.events,
        artifact_vault=artifact_vault,
    )

    tool_registry = ToolRegistry()
    if config.register_default_tools:
        register_phase07_tools(
            tool_registry,
            command_runner=ovr.command_runner,
            http_fetcher=ovr.http_fetcher,
            search_backend=ovr.search_backend,
            allow_private_urls_for_test=ovr.allow_private_urls_for_test,
            registered_at=boot_ts,
        )
    evaluator = PolicyEvaluator(
        rules=build_default_policy_rules(),
        registered_tools=sorted(tool_registry.registered_tool_ids()),
    )
    permission_manager = PermissionManager(
        evaluator=evaluator,
        journal=store.events,
        approval_service=approval_service,
    )
    artifact_vault._permissions = permission_manager
    evidence_vault._permissions = permission_manager

    agent_registry = AgentRegistryService(
        repository=store.agents,
        permission_manager=permission_manager,
        registered_tools=sorted(tool_registry.registered_tool_ids()),
    )

    tool_runtime = ovr.tool_runtime or ToolRuntime(
        registry=tool_registry,
        permission_manager=permission_manager,
        journal=store.events,
        tool_repo=store.tools,
        agent_registry=agent_registry,
    )

    skills_root = config.runtime_dir / "skills"
    skills_root.mkdir(parents=True, exist_ok=True)
    skill_service_holder: dict[str, SkillLifecycleService | None] = {"svc": None}

    def _list_approved_village_skills() -> list[dict[str, str]]:
        svc = skill_service_holder["svc"]
        if svc is None:
            return []
        items: list[dict[str, str]] = []
        for d in svc.list_approved_skills():
            pkg = svc.get_package(d.skill_id, d.version)
            items.append(
                {
                    "id": d.skill_id,
                    "name": pkg.frontmatter.name if pkg is not None else d.skill_id,
                    "description": d.summary,
                }
            )
        return items

    def _locate_approved_village_skill(skill_name: str) -> Path | None:
        svc = skill_service_holder["svc"]
        if svc is None:
            return None
        ptr = svc.get_active_pointer(skill_name)
        if ptr is None or ptr.active_version is None:
            return None
        pkg = svc.get_package(skill_name, ptr.active_version)
        if pkg is None or pkg.lifecycle_status != "APPROVED" or pkg.storage_zone != "approved":
            return None
        cand = skills_root / "approved" / pkg.skill_id / pkg.version
        return cand if (cand / "SKILL.md").is_file() else None

    shared_skill_bridge = AntigravitySkillBridge(
        approved_skill_lister=_list_approved_village_skills,
        approved_skill_locator=_locate_approved_village_skill,
    )

    def _read_approved_skill_markdown(skill_name: str) -> str | None:
        svc = skill_service_holder["svc"]
        if svc is None:
            return None
        try:
            return svc.get_active_skill_markdown(skill_name)
        except Exception:
            return None

    cred_resolver = ovr.credential_resolver or EnvCredentialResolver(
        dotenv_path=resolve_dotenv_path(config)
    )
    engine_registry = ovr.engine_registry or EngineRegistry()
    if ovr.engine_registry is None:
        if engine_registry.get_adapter("antigravity_cli") is None:
            engine_registry.register_adapter(
                AntigravityEngineAdapter(skill_bridge=shared_skill_bridge),
                set_default_for_provider=True,
            )
        if engine_registry.get_adapter("gemini_api") is None:
            engine_registry.register_adapter(
                GoogleGeminiAdapter(
                    credential_resolver=cred_resolver,
                    skill_markdown_resolver=_read_approved_skill_markdown,
                ),
                set_default_for_provider=True,
            )
        for http_adapter in build_default_http_adapters(
            credential_resolver=cred_resolver,
            skill_markdown_resolver=_read_approved_skill_markdown,
        ):
            if engine_registry.get_adapter(http_adapter.adapter_id) is None:
                engine_registry.register_adapter(http_adapter, set_default_for_provider=True)
    for extra in ovr.extra_adapters:
        engine_registry.register_adapter(extra, set_default_for_provider=True)

    provider_manager = ProviderManagementService(
        engine_registry=engine_registry,
        credential_resolver=cred_resolver,
        connection_store=store.metadata,
    )
    provider_manager.hydrate_from_store()

    default_conns = ovr.default_connections
    if default_conns is None:
        conns_to_seed = [
            EngineConnectionRef(
                connection_id=config.default_connection_id,
                provider_id=config.default_provider_id,
                default_model_id=config.default_model_id,
                enabled=True,
            )
        ]
        if config.default_provider_id == "antigravity" and config.default_connection_id != "default_antigravity":
            conns_to_seed.append(
                EngineConnectionRef(
                    connection_id="default_antigravity",
                    provider_id="antigravity",
                    default_model_id=config.default_model_id,
                    enabled=True,
                )
            )
        default_conns = conns_to_seed

    for conn_ref in default_conns:
        if store.metadata.get_engine_connection(conn_ref.provider_id, conn_ref.connection_id) is None:
            provider_manager.register_and_persist_connection(conn_ref)
        elif engine_registry.connections.get(conn_ref.connection_id) is None:
            engine_registry.connections.register(conn_ref)

    boot_ctx = _bootstrap_auth()
    dept_manifests: dict[str, Any] = {}
    if config.agents_dir is not None and config.agents_dir.exists():
        depts_dir = config.agents_dir / "departments"
        if depts_dir.is_dir():
            dept_manifests = load_department_manifests(depts_dir)
        for manifest_path in sorted(config.agents_dir.rglob("agent.yaml")):
            if "departments" in manifest_path.parts:
                continue
            manifest = load_agent_manifest_file(manifest_path, allowed_root=config.agents_dir)
            if agent_registry.get_agent(manifest.id) is None:
                agent_registry.register_agent(
                    manifest,
                    auth_context=boot_ctx,
                    timestamp=boot_ts,
                    initial_status="ACTIVE",
                    source_path=manifest_path.relative_to(config.agents_dir).as_posix(),
                )

    if config.seed_r1_specialists and config.agents_dir is not None and config.agents_dir.exists():
        for raw_manifest in load_r1_specialist_manifests():
            r1_manifest = AgentManifest.model_validate(raw_manifest)
            if agent_registry.get_agent(r1_manifest.id) is None:
                agent_registry.register_agent(
                    r1_manifest,
                    auth_context=boot_ctx,
                    timestamp=boot_ts,
                    initial_status="ACTIVE",
                    source_path=None,
                    correlation_id="boot-r1-specialists",
                )

    scheduler_service = ExecutionSchedulerService(
        permission_manager=permission_manager,
        scheduler_repository=store.scheduler,
    )
    resources_service = ResourcesDepartmentService(
        permission_manager=permission_manager,
        journal=store.events,
        metadata_repo=store.metadata,
        tool_invoker=tool_runtime,
        ledger_repository=store.resources,
    )
    reception_service = ReceptionDepartmentService(
        permission_manager=permission_manager,
        journal=store.events,
        notification_store=store.metadata,
        intake_repository=store.reception,
    )
    interrupt_service = InterruptRoutingService(
        permission_manager=permission_manager,
        journal=store.events,
        interrupt_repository=store.interrupts,
    )

    known_providers = sorted(
        {a["provider_id"] for a in engine_registry.list_adapters()} | {config.default_provider_id}
    )
    allowed_conns = sorted(c.connection_id for c in engine_registry.connections.list_connections())

    planning_service = MasterPlanningService(
        plan_repo=store.plans,
        agent_registry=agent_registry,
        permission_manager=permission_manager,
        workspace_root=config.workspace_root,
        engine_registry=engine_registry,
        allowed_providers=known_providers,
        allowed_connections=allowed_conns,
        registered_tools=sorted(tool_registry.registered_tool_ids()),
    )
    team_builder = DynamicTeamBuilderService(
        team_repo=store.teams,
        plan_repo=store.plans,
        agent_registry=agent_registry,
        permission_manager=permission_manager,
        allowed_providers=known_providers,
        allowed_connections=allowed_conns,
        registered_tools=sorted(tool_registry.registered_tool_ids()),
        department_manifests=dept_manifests or None,
    )
    worker_sessions = WorkerSessionLifecycleService(
        worker_session_repo=store.worker_sessions,
        task_repo=store.tasks,
        run_repo=store.runs,
        metadata_repo=store.metadata,
        event_journal=store.events,
        plan_repo=store.plans,
        team_repo=store.teams,
        agent_registry=agent_registry,
        permission_manager=permission_manager,
        engine_registry=engine_registry,
        lifecycle_controller=lifecycle_controller,
        approval_service=approval_service,
        handoff_repo=store.handoffs,
        connection_resolver=engine_registry.connections.get,
        tool_runtime=tool_runtime,
        artifact_vault=artifact_vault,
        lease_checker=scheduler_service,
        budget_checker=resources_service,
    )
    handoff_service = WorkerHandoffService(
        handoff_repo=store.handoffs,
        worker_session_repo=store.worker_sessions,
        task_repo=store.tasks,
        run_repo=store.runs,
        metadata_repo=store.metadata,
        plan_repo=store.plans,
        team_repo=store.teams,
        agent_registry=agent_registry,
        permission_manager=permission_manager,
        approval_service=approval_service,
    )
    meeting_coordinator = MeetingCoordinatorService(
        collaboration_repo=store.collaboration,
        task_repo=store.tasks,
        run_repo=store.runs,
        plan_repo=store.plans,
        team_repo=store.teams,
        agent_registry=agent_registry,
        permission_manager=permission_manager,
        event_journal=store.events,
    )
    collaboration_delivery = CollaborationDeliveryService(
        collaboration_repo=store.collaboration,
        handoff_repo=store.handoffs,
        task_repo=store.tasks,
        run_repo=store.runs,
        metadata_repo=store.metadata,
        permission_manager=permission_manager,
        artifact_vault=artifact_vault,
    )
    qa_service = QaDepartmentService(
        permission_manager=permission_manager,
        journal=store.events,
        evidence_vault=evidence_vault,
        artifact_vault=artifact_vault,
        tool_invoker=tool_runtime,
    )
    vault_service = VaultDepartmentService(
        permission_manager=permission_manager,
        journal=store.events,
        artifact_vault=artifact_vault,
        knowledge_vault=evidence_vault,
    )
    skill_service = SkillLifecycleService(
        skills_root=skills_root,
        repo=store.skills,
        permission_manager=permission_manager,
        journal=store.events,
        improvement_repo=store.process,
        retrospective_repo=store.process,
    )
    skill_service_holder["svc"] = skill_service
    flow_library = FlowLibraryService(store.flows)
    process_service = ProcessDepartmentService(
        permission_manager=permission_manager,
        journal=store.events,
        history_reader=store.process,
        retrospective_repo=store.process,
        improvement_repo=store.process,
        skill_catalog=skill_service,
    )
    temp_executor = ManagedTempCleanupExecutor(config.managed_temp_root)
    cleanup_service = PostTaskCleanupService(
        permission_manager=permission_manager,
        cleanup_repository=store.cleanup,
        temp_executor=temp_executor,
        retrospective_compiler=process_service if ovr.retrospective_compiler_on_cleanup else None,
    )

    process_reconciler = ProcessLearningReconciler(
        cleanup_store=store.cleanup,
        process_service=process_service,
    )

    def _read_provider_ready_map() -> dict[str, Any]:
        out: dict[str, Any] = {}
        for report in provider_manager.list_connection_health():
            prev = out.get(report.provider_id)
            ready_flag = bool(report.healthy) or (bool(prev and prev.get("ready")))
            out[report.provider_id] = {
                "ready": ready_flag,
                "reason": report.detail,
                "credential_status": report.credential_status,
                "connection_count": (prev["connection_count"] + 1) if prev else 1,
            }
        return out

    capability_registry = CapabilityRegistryService(
        repo=store.learning,
        journal=store.events,
        agent_registry_repo=agent_registry,
        skills_repo=store.skills,
        tool_registry=tool_registry,
        provider_status_reader=_read_provider_ready_map,
    )
    experience_capture = ExperienceCaptureService(
        repo=store.learning,
        journal=store.events,
        process_service=process_service,
        flow_library=flow_library,
        knowledge_vault=evidence_vault,
        capability_registry=capability_registry,
        resources_repo=store.resources,
        retrospective_repo=store.process,
        artifact_repo=artifact_vault,
        evidence_repo=evidence_vault,
    )
    learning_campaigns = LearningCampaignService(
        repo=store.learning,
        journal=store.events,
    )
    task_generator = AutonomousTaskGenerator(
        repo=store.learning,
        capabilities=capability_registry,
    )
    skill_factory = SkillFactoryOrchestrator(
        learning_repo=store.learning,
        skill_service=skill_service,
        process_service=process_service,
        capabilities=capability_registry,
        journal=store.events,
    )

    def _discover_skills_for_step(*, prompt: str, agent_id: str, **_kwargs: Any) -> list[str]:
        rec = agent_registry.get_agent(agent_id)
        dept = rec.manifest.department if rec else None
        allowed_tools = list(rec.manifest.tools.allowed) if rec else []
        return skill_factory.discover_approved_skills_for_task(
            prompt=prompt,
            department=dept,
            agent_allowed_tools=allowed_tools,
            limit=3,
        )
    startup_recovery = StartupRecoveryService(
        task_reader=store.tasks,
        run_reader=store.runs,
        event_journal=store.events,
        lifecycle_controller=lifecycle_controller,
        scheduler_service=scheduler_service,
        worker_session_service=worker_sessions,
        resource_recovery=store.resources,
        cleanup_recovery=store.cleanup,
        cleanup_service=cleanup_service,
        interrupt_service=interrupt_service,
        process_reconciler=process_reconciler,
    )

    recovery_report: StartupRecoveryReport | None = None
    if config.enable_startup_recovery:
        recovery_report = startup_recovery.recover_on_startup(
            auth_context=boot_ctx,
            timestamp=boot_ts,
            schema_version=schema_version,
            hydrated_connections_count=len(engine_registry.connections.list_connections()),
            run_incomplete_cleanups=True,
            run_process_reconciler=ovr.run_process_reconciler_on_startup,
        )

    coordinator = ApplicationCoordinator(
        config=config,
        task_repo=store.tasks,
        run_repo=store.runs,
        metadata_repo=store.metadata,
        plan_repo=store.plans,
        team_repo=store.teams,
        event_journal=store.events,
        workflow_service=workflow_service,
        lifecycle_controller=lifecycle_controller,
        permission_manager=permission_manager,
        approval_service=approval_service,
        artifact_vault=artifact_vault,
        evidence_vault=evidence_vault,
        reception_service=reception_service,
        interrupt_service=interrupt_service,
        planning_service=planning_service,
        team_builder=team_builder,
        worker_sessions=worker_sessions,
        handoff_service=handoff_service,
        meeting_coordinator=meeting_coordinator,
        collaboration_delivery=collaboration_delivery,
        scheduler_service=scheduler_service,
        resources_service=resources_service,
        qa_service=qa_service,
        vault_service=vault_service,
        cleanup_service=cleanup_service,
        process_reconciler=process_reconciler,
        provider_manager=provider_manager,
        deliverable_renderer=render_deliverable_bytes,
        experience_capture_hook=experience_capture.capture_from_task_outcome,
        skill_discovery_fn=_discover_skills_for_step,
    )
    unified_runtime = UnifiedAgentRuntime(coordinator=coordinator)
    command_service = ApplicationCommandService(coordinator=coordinator)
    read_service = ApplicationReadService(
        task_repo=store.tasks,
        run_repo=store.runs,
        metadata_repo=store.metadata,
        plan_repo=store.plans,
        team_repo=store.teams,
        reception_repo=store.reception,
        scheduler_repo=store.scheduler,
        resources_repo=store.resources,
        resources_service=resources_service,
        cleanup_repo=store.cleanup,
        process_repo=store.process,
        event_journal=store.events,
        agent_registry=agent_registry,
        worker_sessions=worker_sessions,
        artifact_vault=artifact_vault,
        evidence_vault=evidence_vault,
        permission_manager=permission_manager,
        approval_repo=store.approvals,
        collaboration_repo=store.collaboration,
        skills_repo=store.skills,
        skill_service=skill_service,
        provider_manager=provider_manager,
        engine_registry=engine_registry,
        department_manifests=dept_manifests,
        interrupt_repo=store.interrupts,
        default_provider_id=config.default_provider_id,
        default_connection_id=config.default_connection_id,
        default_model_id=config.default_model_id,
    )

    logger.info(
        "Built ApplicationContainer db=%s schema_v=%d recovery=%s",
        config.db_path,
        schema_version,
        config.enable_startup_recovery,
    )
    return ApplicationContainer(
        config=config,
        store=store,
        schema_version=schema_version,
        workflow_service=workflow_service,
        lifecycle_controller=lifecycle_controller,
        approval_service=approval_service,
        permission_manager=permission_manager,
        artifact_vault=artifact_vault,
        evidence_vault=evidence_vault,
        tool_registry=tool_registry,
        tool_runtime=tool_runtime,
        engine_registry=engine_registry,
        provider_manager=provider_manager,
        agent_registry=agent_registry,
        reception_service=reception_service,
        interrupt_service=interrupt_service,
        planning_service=planning_service,
        team_builder=team_builder,
        worker_sessions=worker_sessions,
        handoff_service=handoff_service,
        meeting_coordinator=meeting_coordinator,
        collaboration_delivery=collaboration_delivery,
        scheduler_service=scheduler_service,
        resources_service=resources_service,
        qa_service=qa_service,
        vault_service=vault_service,
        process_service=process_service,
        cleanup_service=cleanup_service,
        skill_service=skill_service,
        skill_factory=skill_factory,
        task_generator=task_generator,
        skill_bridge=shared_skill_bridge,
        flow_library=flow_library,
        process_reconciler=process_reconciler,
        capability_registry=capability_registry,
        experience_capture=experience_capture,
        learning_campaigns=learning_campaigns,
        startup_recovery=startup_recovery,
        coordinator=coordinator,
        unified_runtime=unified_runtime,
        command_service=command_service,
        read_service=read_service,
        startup_recovery_report=recovery_report,
        department_manifests=dept_manifests,
    )


def shutdown_application(container: ApplicationContainer) -> None:
    """Release all pooled SQLite connections and runtime locks cleanly."""
    container.store.close()
    logger.info("Shutdown ApplicationContainer cleanly for db=%s", container.config.db_path)


__all__ = [
    "ApplicationContainer",
    "ApplicationOverrides",
    "build_application_container",
    "shutdown_application",
]
