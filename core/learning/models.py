"""Pydantic v2 domain models and repository protocol for Phase 16.5 Continuous Learning."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal, Protocol
import uuid

from pydantic import BaseModel, ConfigDict, Field, field_validator

ExperienceClassification = Literal[
    "SUCCESSFUL",
    "FAILED",
    "RECOVERED",
    "UNVERIFIED",
    "PARTIAL",
]

CapabilityStatus = Literal[
    "UNKNOWN",
    "MISSING_SKILL",
    "MISSING_TOOL",
    "MISSING_MODEL_CAPABILITY",
    "IN_PROGRESS",
    "VERIFIED",
    "MASTERED",
    "NEEDS_REFRESH",
]

CapabilityGapReason = Literal[
    "NONE",
    "SKILL_GAP",
    "TOOL_GAP",
    "MODEL_GAP",
    "INSUFFICIENT_EVIDENCE",
]

CampaignStatus = Literal[
    "PROPOSED",
    "APPROVED",
    "QUEUED",
    "RUNNING",
    "PAUSED",
    "WAITING_FOR_RESOURCES",
    "COMPLETED",
    "FAILED",
    "CANCELLED",
    "BLOCKED",
    "NEEDS_REVIEW",
]

CampaignStage = Literal[
    "RESEARCH",
    "PRACTICE",
    "TEST",
    "REFLECT",
    "EXTRACT",
    "VERIFY",
    "REUSE",
    "TRANSFER",
]

CampaignTaskStatus = Literal[
    "PENDING",
    "RUNNING",
    "COMPLETED",
    "FAILED",
    "SKIPPED",
    "CANCELLED",
    "WAITING_FOR_RESOURCES",
]

SkillCompatibilityStatus = Literal[
    "COMPATIBLE",
    "DEGRADED",
    "INCOMPATIBLE",
    "UNVERIFIED",
    "BLOCKED_BY_ENVIRONMENT",
]

CapabilityLevel = Literal[1, 2, 3, 4, 5, 6, 7]

ExecutionEvidenceMode = Literal["single_turn_synthesis", "tool_grounded"]


def utc_now() -> datetime:
    """Return the current UTC timestamp."""
    return datetime.now(timezone.utc)


def new_learning_id(prefix: str) -> str:
    """Generate a compact unique identifier with the requested prefix."""
    return f"{prefix}_{uuid.uuid4().hex[:14]}"


class LearningExperienceRecord(BaseModel):
    """Structured execution experience distilled from a completed, failed, or cancelled task."""

    model_config = ConfigDict(extra="forbid")

    experience_id: str = Field(default_factory=lambda: new_learning_id("exp"))
    idempotency_key: str
    task_id: str
    run_id: str | None = None
    retrospective_id: str | None = None
    campaign_id: str | None = None
    campaign_task_id: str | None = None
    department: str = "orchestration"
    agent_ids: list[str] = Field(default_factory=list)
    provider_id: str | None = None
    model_id: str | None = None
    classification: ExperienceClassification
    task_status: str
    qa_status: str = "UNKNOWN"
    capability_tags: list[str] = Field(default_factory=list)
    tools_used: list[str] = Field(default_factory=list)
    skills_invoked: list[str] = Field(default_factory=list)
    error_signatures: list[str] = Field(default_factory=list)
    summary: str
    lessons: list[str] = Field(default_factory=list)
    retry_count: int = Field(default=0, ge=0)
    duration_ms: int | None = Field(default=None, ge=0)
    total_tokens: int | None = Field(default=None, ge=0)
    actual_cost_usd: float | None = Field(default=None, ge=0.0)
    telemetry_status: str = "UNAVAILABLE_FROM_PROVIDER"
    artifact_ids: list[str] = Field(default_factory=list)
    evidence_ids: list[str] = Field(default_factory=list)
    execution_evidence_mode: ExecutionEvidenceMode = "single_turn_synthesis"
    created_at: datetime = Field(default_factory=utc_now)


class CapabilityRecord(BaseModel):
    """Persistent capability entry tracked across the 9 departments and curriculum levels 1-7."""

    model_config = ConfigDict(extra="forbid")

    capability_id: str
    name: str
    domain: str
    department: str
    level: int = Field(ge=1, le=7)
    status: CapabilityStatus = "UNKNOWN"
    gap_reason: CapabilityGapReason = "NONE"
    prerequisites: list[str] = Field(default_factory=list)
    required_tools: list[str] = Field(default_factory=list)
    linked_skill_ids: list[str] = Field(default_factory=list)
    target_pass_rate: float = Field(default=0.8, gt=0.0, le=1.0)
    baseline_score: float | None = Field(default=None, ge=0.0, le=1.0)
    current_score: float | None = Field(default=None, ge=0.0, le=1.0)
    transfer_score: float | None = Field(default=None, ge=0.0, le=1.0)
    practice_count: int = Field(default=0, ge=0)
    success_count: int = Field(default=0, ge=0)
    failure_count: int = Field(default=0, ge=0)
    last_practiced_at: datetime | None = None
    last_verified_at: datetime | None = None
    evidence_summary: str = ""
    updated_at: datetime = Field(default_factory=utc_now)


class CapabilityAssessmentRecord(BaseModel):
    """Immutable snapshot of AI-Village capability, skill, tool, and model readiness."""

    model_config = ConfigDict(extra="forbid")

    assessment_id: str = Field(default_factory=lambda: new_learning_id("asm"))
    scope: str = "full_village"
    assessed_by: str
    snapshot: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=utc_now)


class CampaignLimits(BaseModel):
    """Hard execution and quota safety limits enforced on every learning wave."""

    model_config = ConfigDict(extra="forbid")

    max_tasks_per_wave: int = Field(default=6, ge=1, le=50)
    max_retries_per_task: int = Field(default=1, ge=0, le=3)
    max_consecutive_failures: int = Field(default=2, ge=1, le=20)
    step_timeout_seconds: float = Field(default=600.0, gt=0.0, le=3600.0)
    max_tokens_per_wave: int | None = Field(default=None, ge=100)
    max_failure_rate: float = Field(default=0.6, gt=0.0, le=1.0)
    min_pattern_occurrences: int = Field(default=2, ge=2, le=20)

    @field_validator("step_timeout_seconds")
    @classmethod
    def _cap_timeout(cls, value: float) -> float:
        return round(float(value), 2)


class LearningCampaignRecord(BaseModel):
    """Persistent autonomous learning campaign state with checkpointing across restarts."""

    model_config = ConfigDict(extra="forbid")

    campaign_id: str = Field(default_factory=lambda: new_learning_id("cmp"))
    title: str
    goal: str
    status: CampaignStatus = "APPROVED"
    target_departments: list[str] = Field(default_factory=list)
    target_capability_ids: list[str] = Field(default_factory=list)
    limits: CampaignLimits = Field(default_factory=CampaignLimits)
    checkpoint: dict[str, Any] = Field(default_factory=dict)
    progress: dict[str, Any] = Field(default_factory=dict)
    pause_reason: str | None = None
    approval_id: str | None = None
    created_by: str
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)
    completed_at: datetime | None = None


class LearningCampaignTaskRecord(BaseModel):
    """Individual sandbox practice, research, verify, or transfer task inside a campaign."""

    model_config = ConfigDict(extra="forbid")

    campaign_task_id: str = Field(default_factory=lambda: new_learning_id("ctk"))
    campaign_id: str
    wave_number: int = Field(default=1, ge=1)
    sequence_index: int = Field(default=0, ge=0)
    stage: CampaignStage = "PRACTICE"
    department: str
    capability_id: str
    dedup_fingerprint: str
    title: str
    prompt: str
    expected_outputs: list[str] = Field(default_factory=list)
    acceptance_criteria: list[str] = Field(default_factory=list)
    execution_evidence_mode: ExecutionEvidenceMode = "single_turn_synthesis"
    status: CampaignTaskStatus = "PENDING"
    attempt_count: int = Field(default=0, ge=0)
    runtime_task_id: str | None = None
    experience_id: str | None = None
    skill_id: str | None = None
    outcome_summary: str = ""
    tokens_used: int | None = Field(default=None, ge=0)
    error_message: str | None = None
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)


class SkillCompatibilityRecord(BaseModel):
    """Compatibility entry mapping a Skill version to tested providers and models."""

    model_config = ConfigDict(extra="forbid")

    skill_id: str
    skill_version: str
    provider_id: str
    model_id: str = "*"
    status: SkillCompatibilityStatus = "UNVERIFIED"
    notes: str = ""
    last_verified_at: datetime | None = None
    evidence_ref: str | None = None


class LearningOverviewDTO(BaseModel):
    """Aggregated read model summarizing AI-Village learning memory truthfully."""

    model_config = ConfigDict(extra="forbid")

    experience_count: int = 0
    experiences_by_classification: dict[str, int] = Field(default_factory=dict)
    capability_count: int = 0
    capabilities_by_status: dict[str, int] = Field(default_factory=dict)
    campaign_count: int = 0
    campaigns_by_status: dict[str, int] = Field(default_factory=dict)
    skill_package_count: int = 0
    approved_skill_count: int = 0
    candidate_skill_count: int = 0
    improvement_suggestion_count: int = 0
    knowledge_entry_count: int = 0
    total_measured_tokens: int | None = None
    total_actual_cost_usd: float | None = None
    latest_assessment: CapabilityAssessmentRecord | None = None


class LearningRepositoryPort(Protocol):
    """Abstract storage port injected into core/learning services from storage/."""

    def upsert_experience(self, record: LearningExperienceRecord) -> tuple[LearningExperienceRecord, bool]:
        """Insert or return existing LearningExperienceRecord idempotently."""

    def list_experiences(
        self,
        *,
        department: str | None = None,
        classification: str | None = None,
        campaign_id: str | None = None,
        limit: int = 100,
    ) -> list[LearningExperienceRecord]:
        """List stored experience records filtered optionally."""

    def upsert_capability(self, record: CapabilityRecord) -> CapabilityRecord:
        """Insert or update a capability record."""

    def get_capability(self, capability_id: str) -> CapabilityRecord | None:
        """Fetch one capability record."""

    def list_capabilities(
        self,
        *,
        department: str | None = None,
        level: int | None = None,
        status: str | None = None,
    ) -> list[CapabilityRecord]:
        """List capabilities sorted by level and capability_id."""

    def insert_assessment(self, record: CapabilityAssessmentRecord) -> CapabilityAssessmentRecord:
        """Persist an immutable capability assessment snapshot."""

    def get_latest_assessment(self) -> CapabilityAssessmentRecord | None:
        """Return the most recent capability assessment snapshot."""

    def save_campaign(self, campaign: LearningCampaignRecord) -> LearningCampaignRecord:
        """Create or update a learning campaign record."""

    def get_campaign(self, campaign_id: str) -> LearningCampaignRecord | None:
        """Fetch one campaign record."""

    def list_campaigns(
        self,
        *,
        status: str | None = None,
        limit: int = 50,
    ) -> list[LearningCampaignRecord]:
        """List learning campaigns."""

    def upsert_campaign_task(
        self,
        task: LearningCampaignTaskRecord,
    ) -> tuple[LearningCampaignTaskRecord, bool]:
        """Persist or deduplicate a campaign task item."""

    def update_campaign_task(self, task: LearningCampaignTaskRecord) -> LearningCampaignTaskRecord:
        """Update execution state of a campaign task item."""

    def list_campaign_tasks(self, campaign_id: str) -> list[LearningCampaignTaskRecord]:
        """List campaign tasks ordered by wave and sequence index."""

    def upsert_skill_compatibility(self, record: SkillCompatibilityRecord) -> SkillCompatibilityRecord:
        """Record or update skill/provider/model compatibility."""

    def list_skill_compatibility(
        self,
        *,
        skill_id: str | None = None,
        provider_id: str | None = None,
    ) -> list[SkillCompatibilityRecord]:
        """List compatibility matrix records."""

    def get_learning_overview_counts(self) -> dict[str, Any]:
        """Return aggregated real database counts without fabricated estimates."""
