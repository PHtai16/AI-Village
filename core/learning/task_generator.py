"""Autonomous Department Practice & Transfer Task Generator (AST-pure)."""

from __future__ import annotations

from datetime import datetime
import hashlib
from typing import Any, Sequence

from core.learning.capabilities import CapabilityRegistryService
from core.learning.models import (
    CampaignStage,
    CapabilityRecord,
    LearningCampaignTaskRecord,
    LearningRepositoryPort,
    utc_now,
)

# Concise domain-grounded task generators per department ensuring isolated outputs inside workspace/{task_id}/outputs/.
_DEPT_STAGE_SPECS: dict[str, dict[str, Any]] = {
    "reception": {
        "outputs": ["workspace/{task_id}/outputs/triage_plan.md"],
        "criteria": [
            "Classify urgency, impact, and scope clearly.",
            "List clarifying questions separately from actionable tasks.",
        ],
        "prompt_template": (
            "[Learning Practice - {cap_id} ({stage})]\n"
            "Triage the ambiguous multi-part user brief cleanly inside workspace/{{task_id}}/outputs/triage_plan.md:\n"
            "Brief: 'Build a monthly department KPI CSV summary, clarify whether Vietnamese executive DOCX is needed, "
            "and separate an urgent API timeout alert from regular work.'\n"
            "Deliver a structured triage matrix with severity, routing department, and missing inputs."
        ),
    },
    "marketing": {
        "outputs": ["workspace/{task_id}/outputs/research_brief.md"],
        "criteria": [
            "Separate verified observations from assumptions.",
            "Include structured comparison table and concrete recommendations.",
        ],
        "prompt_template": (
            "[Learning Practice - {cap_id} ({stage})]\n"
            "Synthesize an evidence-backed technical comparison inside workspace/{{task_id}}/outputs/research_brief.md "
            "for capability '{cap_name}'. Compare 3 structured approaches across reliability, maintainability, "
            "observability, and verification criteria without inventing unverified benchmark numbers."
        ),
    },
    "service": {
        "outputs": ["workspace/{task_id}/outputs/service_report.md"],
        "criteria": [
            "Clean Markdown formatting with structured headings and summary table.",
            "Zero fabricated metrics; mark missing figures explicitly.",
        ],
        "prompt_template": (
            "[Learning Practice - {cap_id} ({stage})]\n"
            "Produce a client-ready structured operational report inside workspace/{{task_id}}/outputs/service_report.md "
            "for capability '{cap_name}'. Include executive summary, structured KPI table, edge-case notes, "
            "and explicit verification checklist."
        ),
    },
    "it": {
        "outputs": ["workspace/{task_id}/outputs/solution.md"],
        "criteria": [
            "Cover happy path, invalid/empty input edge cases, and verification steps.",
            "Include self-contained runnable Python snippet and test assertions.",
        ],
        "prompt_template": (
            "[Learning Practice - {cap_id} ({stage})]\n"
            "Design and document a production-clean Python solution plus pytest test cases inside "
            "workspace/{{task_id}}/outputs/solution.md addressing capability '{cap_name}'. "
            "Include strict type hints, explicit exception handling, happy path and failure path tests."
        ),
    },
    "qa": {
        "outputs": ["workspace/{task_id}/outputs/qa_audit.md"],
        "criteria": [
            "Define deterministic pass/fail criteria and boundary cases.",
            "Verify evidence integrity rules without rubber-stamping.",
        ],
        "prompt_template": (
            "[Learning Practice - {cap_id} ({stage})]\n"
            "Author an independent QA verification checklist and mutation/edge-case test matrix inside "
            "workspace/{{task_id}}/outputs/qa_audit.md for capability '{cap_name}'. "
            "Include explicit pass/fail thresholds, negative inputs, and SHA-256 integrity checks."
        ),
    },
    "process": {
        "outputs": ["workspace/{task_id}/outputs/skill_blueprint.md"],
        "criteria": [
            "Identify repeated bottlenecks and anti-triggers accurately.",
            "Outline all 10 SKILL_SPEC contract sections.",
        ],
        "prompt_template": (
            "[Learning Practice - {cap_id} ({stage})]\n"
            "Analyze repeatable workflow patterns for capability '{cap_name}' and draft a 10-section "
            "reusable playbook blueprint inside workspace/{{task_id}}/outputs/skill_blueprint.md "
            "covering Triggers, Anti-Triggers, Inputs, Outputs, Steps, Security, DoD, Evidence, and Error Recovery."
        ),
    },
    "resources": {
        "outputs": ["workspace/{task_id}/outputs/resource_audit.md"],
        "criteria": [
            "Preserve null/None semantics when provider metrics are absent.",
            "Define realistic token/timeout/concurrency guardrails.",
        ],
        "prompt_template": (
            "[Learning Practice - {cap_id} ({stage})]\n"
            "Write a truthful quota and resource-control specification inside "
            "workspace/{{task_id}}/outputs/resource_audit.md for capability '{cap_name}'. "
            "Detail concurrency limits, SHARED vs PROVEN_INDEPENDENT bucket rules, and null cost preservation."
        ),
    },
    "hr": {
        "outputs": ["workspace/{task_id}/outputs/capability_gap_plan.md"],
        "criteria": [
            "Distinguish missing skills vs missing tools vs missing model capabilities.",
            "Map gaps cleanly without violating static agent role limits.",
        ],
        "prompt_template": (
            "[Learning Practice - {cap_id} ({stage})]\n"
            "Evaluate multi-department readiness inside workspace/{{task_id}}/outputs/capability_gap_plan.md "
            "for capability '{cap_name}'. Distinguish SKILL_GAP, TOOL_GAP, and MODEL_GAP and recommend safe remediation."
        ),
    },
    "vault": {
        "outputs": ["workspace/{task_id}/outputs/knowledge_note.md"],
        "criteria": [
            "Normalize metadata tags, scope boundaries, and secret-redaction checks.",
            "Cross-reference evidence artifacts cleanly.",
        ],
        "prompt_template": (
            "[Learning Practice - {cap_id} ({stage})]\n"
            "Create a canonical reusable knowledge entry inside workspace/{{task_id}}/outputs/knowledge_note.md "
            "for capability '{cap_name}' with clean metadata headers, verification status, and cross-agent reuse tips."
        ),
    },
}


class AutonomousTaskGenerator:
    """Generates deduplicated sandbox learning waves and non-identical transfer tasks per department."""

    def __init__(
        self,
        *,
        repo: LearningRepositoryPort,
        capabilities: CapabilityRegistryService,
    ) -> None:
        """Bind generator to capability registry and learning persistence."""
        self._repo = repo
        self._capabilities = capabilities

    def generate_wave(
        self,
        *,
        campaign_id: str,
        departments: Sequence[str] = (),
        levels: Sequence[int] = (),
        max_tasks: int = 6,
        wave_number: int = 1,
        include_mastered: bool = False,
        timestamp: datetime | None = None,
    ) -> list[LearningCampaignTaskRecord]:
        """Generate bounded, deduplicated tasks across priority non-mastered capabilities."""
        now = timestamp or utc_now()
        existing_tasks = self._repo.list_campaign_tasks(campaign_id)
        existing_fps = {t.dedup_fingerprint for t in existing_tasks}
        next_seq = max((t.sequence_index for t in existing_tasks), default=-1) + 1

        # Fetch generous candidate pool so we can interleave across requested departments cleanly.
        candidates = self._capabilities.recommend_next_capabilities(
            departments=departments or None,
            levels=levels or None,
            limit=max(20, max_tasks * 4),
            include_mastered=include_mastered,
        )
        ordered = _interleave_by_department(candidates)
        generated: list[LearningCampaignTaskRecord] = []

        for cap in ordered:
            if len(generated) >= max_tasks:
                break
            stage = _choose_stage_for_capability(cap)
            variant = (cap.practice_count // 2) + 1
            fp = self._fingerprint(cap.capability_id, stage, f"v{variant}")
            if fp in existing_fps:
                fp = self._fingerprint(cap.capability_id, stage, f"w{wave_number}_s{next_seq}")
                if fp in existing_fps:
                    continue
            spec = _DEPT_STAGE_SPECS.get(cap.department, _DEPT_STAGE_SPECS["it"])
            prompt = str(spec["prompt_template"]).format(
                cap_id=cap.capability_id,
                cap_name=cap.name,
                stage=stage,
            )
            generated.append(
                LearningCampaignTaskRecord(
                    campaign_id=campaign_id,
                    wave_number=wave_number,
                    sequence_index=next_seq,
                    stage=stage,
                    department=cap.department,
                    capability_id=cap.capability_id,
                    dedup_fingerprint=fp,
                    title=f"[{cap.department.upper()}] {cap.name} ({stage})",
                    prompt=prompt,
                    expected_outputs=list(spec["outputs"]),
                    acceptance_criteria=list(spec["criteria"]),
                    status="PENDING",
                    created_at=now,
                    updated_at=now,
                )
            )
            existing_fps.add(fp)
            next_seq += 1

        return generated

    def build_transfer_task(
        self,
        *,
        campaign_id: str,
        capability: CapabilityRecord,
        skill_id: str,
        sequence_index: int = 0,
        wave_number: int = 1,
        timestamp: datetime | None = None,
    ) -> LearningCampaignTaskRecord:
        """Build a non-identical transfer task verifying skill generalization across inputs/contexts."""
        now = timestamp or utc_now()
        spec = _DEPT_STAGE_SPECS.get(capability.department, _DEPT_STAGE_SPECS["service"])
        fp = self._fingerprint(capability.capability_id, "TRANSFER", f"{skill_id}_w{wave_number}")
        prompt = (
            f"[Transfer Verification for skill '{skill_id}' on capability '{capability.capability_id}']\n"
            f"Apply verified skill '{skill_id}' to a new unseen scenario variant for '{capability.name}':\n"
            "- Inputs use different naming, extra edge-case formatting, and stricter audit assertions.\n"
            f"- Write verified deliverable to {spec['outputs'][0]}.\n"
            "- Confirm compliance with all Definition of Done and Error Handling steps."
        )
        return LearningCampaignTaskRecord(
            campaign_id=campaign_id,
            wave_number=wave_number,
            sequence_index=sequence_index,
            stage="TRANSFER",
            department=capability.department,
            capability_id=capability.capability_id,
            dedup_fingerprint=fp,
            title=f"[TRANSFER:{capability.department.upper()}] {skill_id} -> {capability.name}",
            prompt=prompt,
            expected_outputs=list(spec["outputs"]),
            acceptance_criteria=list(spec["criteria"]),
            skill_id=skill_id,
            status="PENDING",
            created_at=now,
            updated_at=now,
        )

    @staticmethod
    def _fingerprint(capability_id: str, stage: CampaignStage, variant_key: str) -> str:
        raw = f"{capability_id}:{stage}:{variant_key}".encode("utf-8")
        return hashlib.sha256(raw).hexdigest()[:24]


def _choose_stage_for_capability(cap: CapabilityRecord) -> CampaignStage:
    if cap.practice_count == 0:
        return "PRACTICE" if cap.department != "marketing" else "RESEARCH"
    if cap.linked_skill_ids and cap.transfer_score is None:
        return "TRANSFER"
    if cap.status == "IN_PROGRESS":
        return "TEST"
    return "PRACTICE"


def _interleave_by_department(caps: Sequence[CapabilityRecord]) -> list[CapabilityRecord]:
    buckets: dict[str, list[CapabilityRecord]] = {}
    order: list[str] = []
    for c in caps:
        if c.department not in buckets:
            buckets[c.department] = []
            order.append(c.department)
        buckets[c.department].append(c)

    interleaved: list[CapabilityRecord] = []
    while any(buckets[d] for d in order):
        for d in order:
            if buckets[d]:
                interleaved.append(buckets[d].pop(0))
    return interleaved
