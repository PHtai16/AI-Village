"""Autonomous Department Practice & Transfer Task Generator (AST-pure)."""

from __future__ import annotations

from datetime import datetime
import hashlib
from typing import Any, Sequence

from core.learning.capabilities import CapabilityRegistryService
from core.learning.models import (
    CampaignStage,
    CapabilityRecord,
    ExecutionEvidenceMode,
    LearningCampaignTaskRecord,
    LearningRepositoryPort,
    utc_now,
)

_EXECUTION_BUDGET_RULE = (
    "Execution budget: Reply directly in a single turn with the complete self-contained Markdown "
    "deliverable (300-450 words, concise tables, at most one <= 25 line code snippet). "
    "Do NOT call read_file, search_web, run_command, or scan unrelated files inside this turn; "
    "the coordinator automatically writes and hashes your Markdown output inside workspace/{{task_id}}/outputs/."
)

_TOOL_GROUNDED_RULE = (
    "Tool-grounded verification contract (least-privilege): Stay bounded inside workspace/{{task_id}}/ "
    "and use at most max_tool_calls <= 8 tool calls to write/verify deliverables, run deterministic Python/pytest "
    "checks, and record observed exit codes, stdout summaries, and artifact SHA-256 checksums verbatim "
    "without fabricating results or mutating files outside workspace/{{task_id}}/."
)

_CAPABILITY_SPECIFIC_SPECS: dict[str, dict[str, Any]] = {
    "it_reliability_recovery": {
        "outputs": ["workspace/{task_id}/outputs/reliability_recovery.md"],
        "criteria": [
            "Prevent duplicate writes using deterministic idempotency keys across retries.",
            "Include safe SQLite WAL checkpoint (PRAGMA wal_checkpoint(TRUNCATE)) and busy-timeout handling.",
            "Define deterministic crash recovery for stuck PROCESSING tasks grounded in Knowledge Vault knw_f31a055013054071.",
        ],
        "prompt_template": (
            "[Learning Practice - {cap_id} ({stage})]\n"
            "Design and verify a reliability & crash-recovery runbook + Python implementation inside "
            "workspace/{{task_id}}/outputs/reliability_recovery.md for capability '{cap_name}'.\n"
            "Requirements: (1) deterministic idempotency key deduplication on retried task writes, "
            "(2) SQLite WAL checkpoint (`PRAGMA wal_checkpoint(TRUNCATE)`) and lock-timeout hygiene, "
            "(3) deterministic startup recovery transitions for orphaned PROCESSING tasks back to RECOVERED/FAILED, "
            "and (4) explicitly ground the design in Knowledge Vault reference knw_f31a055013054071.\n"
            + _EXECUTION_BUDGET_RULE
        ),
    },
}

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
            "Deliver a structured triage matrix with severity, routing department, and missing inputs.\n"
            + _EXECUTION_BUDGET_RULE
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
            "observability, and verification criteria without inventing unverified benchmark numbers.\n"
            + _EXECUTION_BUDGET_RULE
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
            "and explicit verification checklist.\n"
            + _EXECUTION_BUDGET_RULE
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
            "Include strict type hints, explicit exception handling, happy path and failure path tests.\n"
            + _EXECUTION_BUDGET_RULE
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
            "Include explicit pass/fail thresholds, negative inputs, and SHA-256 integrity checks.\n"
            + _EXECUTION_BUDGET_RULE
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
            "covering Triggers, Anti-Triggers, Inputs, Outputs, Steps, Security, DoD, Evidence, and Error Recovery.\n"
            + _EXECUTION_BUDGET_RULE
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
            "Detail concurrency limits, SHARED vs PROVEN_INDEPENDENT bucket rules, and null cost preservation.\n"
            + _EXECUTION_BUDGET_RULE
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
            "for capability '{cap_name}'. Distinguish SKILL_GAP, TOOL_GAP, and MODEL_GAP and recommend safe remediation.\n"
            + _EXECUTION_BUDGET_RULE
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
            "for capability '{cap_name}' with clean metadata headers, verification status, and cross-agent reuse tips.\n"
            + _EXECUTION_BUDGET_RULE
        ),
    },
}

_ACADEMIC_RESEARCH_RULE = (
    "Deep-Search & Academic Grounding Rules:\n"
    "- Cite the injected Knowledge Vault URLs/sources (and any peer-reviewed frameworks listed) verbatim.\n"
    "- Never fabricate URLs, DOIs, or benchmark statistics; explicitly separate verified facts from assumptions.\n"
    "- Reply directly in ONE turn (300-450 words, structured comparison table, max 1 concise code block <= 25 lines) "
    "without calling search_web, read_file, or run_command so the turn finishes cleanly within 90 seconds; "
    "the coordinator saves and hashes your deliverable into workspace/{{task_id}}/outputs/ automatically."
)

_ACADEMIC_RESEARCH_SPECS: dict[str, dict[str, Any]] = {
    "reception": {
        "outputs": ["workspace/{task_id}/outputs/academic_intake_framework.md"],
        "criteria": [
            "Reference ITIL 4 / academic triage criteria with verified source URLs.",
            "Provide concrete Vietnamese+English clarification protocol and priority matrix.",
        ],
        "prompt_template": (
            "[Academic Deep-Search - {cap_id} ({stage})]\n"
            "Research ITIL 4 incident/request prioritization & impact-urgency triage matrices for '{cap_name}' and author an "
            "operational intake playbook inside workspace/{{task_id}}/outputs/academic_intake_framework.md.\n"
            + _ACADEMIC_RESEARCH_RULE
        ),
    },
    "marketing": {
        "outputs": ["workspace/{task_id}/outputs/academic_research_synthesis.md"],
        "criteria": [
            "Follow PRISMA 2020 structured evidence reporting with verified URLs.",
            "Include structured comparison table and explicit gap/limitation notes.",
        ],
        "prompt_template": (
            "[Academic Deep-Search - {cap_id} ({stage})]\n"
            "Apply PRISMA 2020 evidence synthesis standards to research '{cap_name}' inside "
            "workspace/{{task_id}}/outputs/academic_research_synthesis.md. Include query strategy, source appraisal table, "
            "and actionable findings.\n"
            + _ACADEMIC_RESEARCH_RULE
        ),
    },
    "service": {
        "outputs": ["workspace/{task_id}/outputs/academic_service_deliverable.md"],
        "criteria": [
            "Ground metrics in ISO/IEC 25012 data quality dimensions with verified citations.",
            "Zero fabricated metrics; mark missing figures explicitly.",
        ],
        "prompt_template": (
            "[Academic Deep-Search - {cap_id} ({stage})]\n"
            "Author an executive client-handover methodology grounded in ISO/IEC 25012 data quality characteristics for "
            "'{cap_name}' inside workspace/{{task_id}}/outputs/academic_service_deliverable.md.\n"
            + _ACADEMIC_RESEARCH_RULE
        ),
    },
    "it": {
        "outputs": ["workspace/{task_id}/outputs/academic_it_architecture.md"],
        "criteria": [
            "Cite RFC 9457 / official Python/SQLite documentation accurately.",
            "Include self-contained type-hinted Python 3.10+ reference implementation & edge-case pytest cases.",
        ],
        "prompt_template": (
            "[Academic Deep-Search - {cap_id} ({stage})]\n"
            "Synthesize RFC 9457 Problem Details & SQLite WAL concurrency standards for '{cap_name}' inside "
            "workspace/{{task_id}}/outputs/academic_it_architecture.md with clean Python 3.10+ code and failure-path tests.\n"
            + _ACADEMIC_RESEARCH_RULE
        ),
    },
    "qa": {
        "outputs": ["workspace/{task_id}/outputs/academic_qa_matrix.md"],
        "criteria": [
            "Cite NIST SP 800-218 SSDF / OWASP Top 10 controls accurately.",
            "Include deterministic pass/fail criteria, negative inputs, and SHA-256 verification gates.",
        ],
        "prompt_template": (
            "[Academic Deep-Search - {cap_id} ({stage})]\n"
            "Build an independent verification & security test matrix citing NIST SP 800-218 SSDF and OWASP principles "
            "for '{cap_name}' inside workspace/{{task_id}}/outputs/academic_qa_matrix.md.\n"
            + _ACADEMIC_RESEARCH_RULE
        ),
    },
    "process": {
        "outputs": ["workspace/{task_id}/outputs/academic_process_playbook.md"],
        "criteria": [
            "Reference Google SRE blameless postmortem principles accurately.",
            "Map all 10 SKILL_SPEC sections clearly without adding unapproved workflow complexity.",
        ],
        "prompt_template": (
            "[Academic Deep-Search - {cap_id} ({stage})]\n"
            "Synthesize Google SRE blameless postmortem & continuous improvement practices for '{cap_name}' inside "
            "workspace/{{task_id}}/outputs/academic_process_playbook.md, including a 10-section SKILL.md blueprint.\n"
            + _ACADEMIC_RESEARCH_RULE
        ),
    },
    "resources": {
        "outputs": ["workspace/{task_id}/outputs/academic_finops_policy.md"],
        "criteria": [
            "Cite FinOps Foundation framework capabilities accurately.",
            "Preserve null/None provider cost semantics alongside SHARED quota bucket controls.",
        ],
        "prompt_template": (
            "[Academic Deep-Search - {cap_id} ({stage})]\n"
            "Research FinOps Foundation accountability & cloud/AI cost governance practices for '{cap_name}' inside "
            "workspace/{{task_id}}/outputs/academic_finops_policy.md with explicit null telemetry rules.\n"
            + _ACADEMIC_RESEARCH_RULE
        ),
    },
    "hr": {
        "outputs": ["workspace/{task_id}/outputs/academic_competency_model.md"],
        "criteria": [
            "Reference revised Bloom taxonomy / Dreyfus model with verified sources.",
            "Separate SKILL_GAP, TOOL_GAP, and MODEL_GAP without violating static agent role limits.",
        ],
        "prompt_template": (
            "[Academic Deep-Search - {cap_id} ({stage})]\n"
            "Apply Bloom's revised taxonomy & Dreyfus skill acquisition stages to '{cap_name}' inside "
            "workspace/{{task_id}}/outputs/academic_competency_model.md to structure 7-level agent readiness diagnostics.\n"
            + _ACADEMIC_RESEARCH_RULE
        ),
    },
    "vault": {
        "outputs": ["workspace/{task_id}/outputs/academic_vault_standard.md"],
        "criteria": [
            "Reference FAIR Data Principles & W3C PROV provenance standards accurately.",
            "Specify metadata tagging, scope boundaries, and secret redaction checks.",
        ],
        "prompt_template": (
            "[Academic Deep-Search - {cap_id} ({stage})]\n"
            "Synthesize FAIR Data Principles & W3C PROV lineage standards for '{cap_name}' inside "
            "workspace/{{task_id}}/outputs/academic_vault_standard.md with concrete knowledge curation checklists.\n"
            + _ACADEMIC_RESEARCH_RULE
        ),
    },
}

COLLABORATION_SCENARIOS: dict[str, dict[str, Any]] = {
    "research_pipeline": {
        "scenario_id": "research_pipeline",
        "title": "[COLLAB] Reception -> Marketing -> Vault Academic Research Pipeline",
        "department": "marketing",
        "capability_id": "multi_domain_research_report",
        "steps": [
            {
                "step_id": "step_01_intake",
                "department": "reception",
                "agent_id": "reception.intake_clerk",
                "title": "Structure & Prioritize Academic Research Brief",
                "depends_on": [],
                "allowed_read_paths": [],
                "expected_outputs": ["workspace/{task_id}/outputs/01_intake_brief.md"],
                "acceptance_criteria": [
                    "Classify research scope, key questions, and verification criteria cleanly.",
                ],
                "prompt": (
                    "[Step 1 - Reception Intake] Reply directly in 250-350 words inside a single turn defining a "
                    "structured academic research brief on reliable multi-agent tool use & telemetry governance. "
                    "Include 3 research questions, ITIL 4 priority matrix, and explicit missing constraints. "
                    "Do NOT call read_file or search_web."
                ),
            },
            {
                "step_id": "step_02_research",
                "department": "marketing",
                "agent_id": "marketing.data_analyst",
                "title": "Synthesize Grounded PRISMA 2020 & RAG Evidence Comparison",
                "depends_on": ["step_01_intake"],
                "allowed_read_paths": ["workspace/{task_id}/outputs/01_intake_brief.md"],
                "expected_outputs": ["workspace/{task_id}/outputs/02_prisma_research.md"],
                "acceptance_criteria": [
                    "Critique upstream intake brief and cite injected Vault sources without fabrication.",
                ],
                "prompt": (
                    "[Step 2 - Marketing Research] Critique and build directly upon the upstream Reception intake excerpt "
                    "provided in your handoff context. Output a 300-450 word PRISMA 2020 evidence synthesis table citing "
                    "the injected Knowledge Vault URLs verbatim and separating verified facts from assumptions. "
                    "Do NOT call read_file or search_web."
                ),
            },
            {
                "step_id": "step_03_vault",
                "department": "vault",
                "agent_id": "vault.knowledge_curator",
                "title": "Normalize FAIR & W3C PROV Knowledge Card Handoff",
                "depends_on": ["step_02_research"],
                "allowed_read_paths": ["workspace/{task_id}/outputs/02_prisma_research.md"],
                "expected_outputs": ["workspace/{task_id}/outputs/03_vault_knowledge_card.md"],
                "acceptance_criteria": [
                    "Apply FAIR & W3C PROV metadata headers and verify zero unredacted secrets.",
                ],
                "prompt": (
                    "[Step 3 - Vault Knowledge Curation] Build directly upon the upstream Marketing synthesis excerpt in your "
                    "handoff context and reply directly (250-400 words) with a FAIR/W3C PROV-O reusable knowledge card "
                    "listing provenance, tags, verified source URLs, and redaction checks. Do NOT call read_file."
                ),
            },
        ],
    },
    "engineering_delivery": {
        "scenario_id": "engineering_delivery",
        "title": "[COLLAB] IT -> QA -> Service Standards-Compliant Engineering Delivery",
        "department": "service",
        "capability_id": "cross_dept_multi_step_delivery",
        "steps": [
            {
                "step_id": "step_01_it",
                "department": "it",
                "agent_id": "it.artifact_worker",
                "title": "Design RFC 9457 Problem-Details Payload Spec & Code",
                "depends_on": [],
                "allowed_read_paths": [],
                "expected_outputs": ["workspace/{task_id}/outputs/01_rfc9457_validator.md"],
                "acceptance_criteria": [
                    "Include typed Python 3.10+ model & boundary validation without guessing external libs.",
                ],
                "prompt": (
                    "[Step 1 - IT Engineering] Reply directly in 300-400 words with a concise RFC 9457 Problem Details spec, "
                    "one <= 25 line Python 3.10+ Pydantic v2 snippet, and 3 failure-path test cases. "
                    "Do NOT call read_file, search_web, or run_command."
                ),
            },
            {
                "step_id": "step_02_qa",
                "department": "qa",
                "agent_id": "qa.security_auditor",
                "title": "Audit Security & Boundary Cases Against NIST SSDF",
                "depends_on": ["step_01_it"],
                "allowed_read_paths": ["workspace/{task_id}/outputs/01_rfc9457_validator.md"],
                "expected_outputs": ["workspace/{task_id}/outputs/02_security_qa_audit.md"],
                "acceptance_criteria": [
                    "Identify negative/injection edge cases and SHA-256 evidence checks.",
                ],
                "prompt": (
                    "[Step 2 - Independent QA] Audit the upstream IT RFC 9457 spec excerpt in your handoff context. "
                    "Reply directly in 280-400 words with a NIST SP 800-218 SSDF & OWASP Top 10 boundary/negative test matrix "
                    "and explicit PASS/FAIL gates. Do NOT call read_file or search_web."
                ),
            },
            {
                "step_id": "step_03_service",
                "department": "service",
                "agent_id": "service.doc_intelligence",
                "title": "Synthesize Executive Handover Brief (ISO 25012)",
                "depends_on": ["step_02_qa"],
                "allowed_read_paths": ["workspace/{task_id}/outputs/02_security_qa_audit.md"],
                "expected_outputs": ["workspace/{task_id}/outputs/03_executive_handover.md"],
                "acceptance_criteria": [
                    "Executive summary reflects IT+QA outputs accurately with zero fabricated metrics.",
                ],
                "prompt": (
                    "[Step 3 - Client Service Handover] Synthesize the upstream QA audit excerpt in your handoff context "
                    "into a 250-380 word executive handover brief grounded in ISO/IEC 25012 data quality criteria with zero "
                    "fabricated numbers. Do NOT call read_file."
                ),
            },
        ],
    },
    "governance_optimization": {
        "scenario_id": "governance_optimization",
        "title": "[COLLAB] Resources -> HR -> Process FinOps & Skill Governance Optimization",
        "department": "qa",
        "capability_id": "complex_conflict_resolution",
        "steps": [
            {
                "step_id": "step_01_resources",
                "department": "resources",
                "agent_id": "resources.ledger_analyst",
                "title": "Evaluate FinOps Quota & Provider Null-Cost Guardrails",
                "depends_on": [],
                "allowed_read_paths": [],
                "expected_outputs": ["workspace/{task_id}/outputs/01_finops_quota_analysis.md"],
                "acceptance_criteria": [
                    "Preserve null costs strictly and model token/timeout budgets accurately.",
                ],
                "prompt": (
                    "[Step 1 - Resources FinOps] Reply directly in 250-380 words analyzing AI-Village training budget "
                    "trade-offs using the FinOps Inform-Optimize-Operate lifecycle while strictly keeping absent provider USD "
                    "costs null. Do NOT call read_file or search_web."
                ),
            },
            {
                "step_id": "step_02_hr",
                "department": "hr",
                "agent_id": "hr.role_architect",
                "title": "Map Competency Gaps & Remediation Ownership",
                "depends_on": ["step_01_resources"],
                "allowed_read_paths": ["workspace/{task_id}/outputs/01_finops_quota_analysis.md"],
                "expected_outputs": ["workspace/{task_id}/outputs/02_competency_gap_matrix.md"],
                "acceptance_criteria": [
                    "Classify SKILL_GAP vs TOOL_GAP vs MODEL_GAP respecting static agent manifests.",
                ],
                "prompt": (
                    "[Step 2 - HR Talent Calibration] Build directly upon the upstream Resources FinOps excerpt in your "
                    "handoff context. Output a 280-400 word Bloom/Dreyfus competency matrix separating SKILL_GAP, TOOL_GAP, "
                    "and MODEL_GAP without altering static manifests. Do NOT call read_file."
                ),
            },
            {
                "step_id": "step_03_process",
                "department": "process",
                "agent_id": "process.retrospective_coach",
                "title": "Draft Blameless Process Playbook Resolving Speed vs Cost",
                "depends_on": ["step_02_hr"],
                "allowed_read_paths": ["workspace/{task_id}/outputs/02_competency_gap_matrix.md"],
                "expected_outputs": ["workspace/{task_id}/outputs/03_process_skill_playbook.md"],
                "acceptance_criteria": [
                    "Reconcile FinOps budget + HR competency matrix into a 10-section SKILL.md blueprint.",
                ],
                "prompt": (
                    "[Step 3 - Process Improvement] Synthesize the upstream HR matrix excerpt in your handoff context into a "
                    "300-420 word Google SRE blameless retrospective & compact 10-section SKILL_SPEC outline balancing speed "
                    "and quota discipline. Do NOT call read_file."
                ),
            },
        ],
    },
}


def get_collaboration_scenario(name: str) -> dict[str, Any]:
    """Return a validated cross-department collaboration DAG template by scenario ID."""
    key = (name or "").strip().lower()
    if key not in COLLABORATION_SCENARIOS:
        valid = ", ".join(sorted(COLLABORATION_SCENARIOS))
        raise ValueError(f"Unknown collaboration scenario '{name}'. Expected one of: {valid}.")
    return COLLABORATION_SCENARIOS[key]


def list_collaboration_scenarios() -> list[dict[str, Any]]:
    """Return concise metadata for all registered cross-department collaboration scenarios."""
    return [
        {
            "scenario_id": v["scenario_id"],
            "title": v["title"],
            "department": v["department"],
            "capability_id": v["capability_id"],
            "departments": [s["department"] for s in v["steps"]],
            "step_count": len(v["steps"]),
        }
        for v in COLLABORATION_SCENARIOS.values()
    ]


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
        track: str = "standard",
        timestamp: datetime | None = None,
    ) -> list[LearningCampaignTaskRecord]:
        """Generate bounded, deduplicated tasks across priority non-mastered capabilities."""
        now = timestamp or utc_now()
        raw_track = str(track or "").strip().lower()
        if raw_track in {"academic", "academic_research"}:
            clean_track = "academic_research"
            evidence_mode: ExecutionEvidenceMode = "single_turn_synthesis"
        elif raw_track in {"tool_grounded", "tool-grounded"}:
            clean_track = "tool_grounded"
            evidence_mode = "tool_grounded"
        else:
            clean_track = "standard"
            evidence_mode = "single_turn_synthesis"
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
            stage: CampaignStage = (
                "RESEARCH" if clean_track == "academic_research" else _choose_stage_for_capability(cap)
            )
            variant = (cap.practice_count // 2) + 1
            if clean_track == "academic_research":
                fp_variant = f"acq:{clean_track}:v{variant}"
            elif clean_track == "tool_grounded":
                fp_variant = f"tg:{clean_track}:v{variant}"
            else:
                fp_variant = f"v{variant}"
            fp = self._fingerprint(cap.capability_id, stage, fp_variant)
            if fp in existing_fps:
                if clean_track == "academic_research":
                    fallback_var = f"acq:{clean_track}:w{wave_number}_s{next_seq}"
                elif clean_track == "tool_grounded":
                    fallback_var = f"tg:{clean_track}:w{wave_number}_s{next_seq}"
                else:
                    fallback_var = f"w{wave_number}_s{next_seq}"
                fp = self._fingerprint(cap.capability_id, stage, fallback_var)
                if fp in existing_fps:
                    continue
            spec_table = _ACADEMIC_RESEARCH_SPECS if clean_track == "academic_research" else _DEPT_STAGE_SPECS
            if clean_track in {"standard", "tool_grounded"} and cap.capability_id in _CAPABILITY_SPECIFIC_SPECS:
                spec = _CAPABILITY_SPECIFIC_SPECS[cap.capability_id]
            else:
                spec = spec_table.get(cap.department, spec_table["it"])
            raw_template = str(spec["prompt_template"])
            if clean_track == "tool_grounded":
                raw_template = raw_template.replace(_EXECUTION_BUDGET_RULE, _TOOL_GROUNDED_RULE).replace(
                    _ACADEMIC_RESEARCH_RULE, _TOOL_GROUNDED_RULE
                )
            prompt = raw_template.format(
                cap_id=cap.capability_id,
                cap_name=cap.name,
                stage=stage,
            )
            if clean_track == "academic_research":
                title_tag = "ACADEMIC RESEARCH"
            elif clean_track == "tool_grounded":
                title_tag = f"{stage} [TOOL-GROUNDED]"
            else:
                title_tag = stage
            generated.append(
                LearningCampaignTaskRecord(
                    campaign_id=campaign_id,
                    wave_number=wave_number,
                    sequence_index=next_seq,
                    stage=stage,
                    department=cap.department,
                    capability_id=cap.capability_id,
                    dedup_fingerprint=fp,
                    title=f"[{cap.department.upper()}] {cap.name} ({title_tag})",
                    prompt=prompt,
                    expected_outputs=list(spec["outputs"]),
                    acceptance_criteria=list(spec["criteria"]),
                    execution_evidence_mode=evidence_mode,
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
