"""Phase 16.5 Continuous Learning & General Capability Development core package (AST-pure)."""

from __future__ import annotations

from importlib import import_module
from typing import Any

_EXPORTS: dict[str, tuple[str, str]] = {
    "CapabilityAssessmentRecord": ("core.learning.models", "CapabilityAssessmentRecord"),
    "CapabilityGapReason": ("core.learning.models", "CapabilityGapReason"),
    "CapabilityLevel": ("core.learning.models", "CapabilityLevel"),
    "CapabilityRecord": ("core.learning.models", "CapabilityRecord"),
    "CapabilityRegistryService": ("core.learning.capabilities", "CapabilityRegistryService"),
    "CapabilityStatus": ("core.learning.models", "CapabilityStatus"),
    "CampaignLimits": ("core.learning.models", "CampaignLimits"),
    "CampaignStage": ("core.learning.models", "CampaignStage"),
    "CampaignStatus": ("core.learning.models", "CampaignStatus"),
    "CampaignTaskExecutionOutcome": ("core.learning.campaigns", "CampaignTaskExecutionOutcome"),
    "CampaignTaskStatus": ("core.learning.models", "CampaignTaskStatus"),
    "DEFAULT_CURRICULUM_SPECS": ("core.learning.capabilities", "DEFAULT_CURRICULUM_SPECS"),
    "ExperienceCaptureService": ("core.learning.experience", "ExperienceCaptureService"),
    "ExperienceClassification": ("core.learning.models", "ExperienceClassification"),
    "LearningCampaignRecord": ("core.learning.models", "LearningCampaignRecord"),
    "LearningCampaignService": ("core.learning.campaigns", "LearningCampaignService"),
    "LearningCampaignTaskRecord": ("core.learning.models", "LearningCampaignTaskRecord"),
    "LearningExperienceRecord": ("core.learning.models", "LearningExperienceRecord"),
    "LearningOverviewDTO": ("core.learning.models", "LearningOverviewDTO"),
    "LearningRepositoryPort": ("core.learning.models", "LearningRepositoryPort"),
    "SkillCompatibilityRecord": ("core.learning.models", "SkillCompatibilityRecord"),
    "SkillCompatibilityStatus": ("core.learning.models", "SkillCompatibilityStatus"),
    "AutonomousTaskGenerator": ("core.learning.task_generator", "AutonomousTaskGenerator"),
    "ExecutionEvidenceMode": ("core.learning.models", "ExecutionEvidenceMode"),
    "SkillAbBenchmarkReport": ("core.learning.skill_factory", "SkillAbBenchmarkReport"),
    "SkillAbRunSample": ("core.learning.skill_factory", "SkillAbRunSample"),
    "SkillFactoryOrchestrator": ("core.learning.skill_factory", "SkillFactoryOrchestrator"),
    "evaluate_ab_benchmark": ("core.learning.skill_factory", "evaluate_ab_benchmark"),
    "qualifies_for_mastered": ("core.learning.capabilities", "qualifies_for_mastered"),
}

__all__ = sorted(_EXPORTS.keys())


def __getattr__(name: str) -> Any:
    """Lazily resolve exported learning symbols while preserving strict layer purity."""
    spec = _EXPORTS.get(name)
    if spec is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    mod_name, attr_name = spec
    mod = import_module(mod_name)
    val = getattr(mod, attr_name)
    globals()[name] = val
    return val
