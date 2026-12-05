-- AI Village Schema Migration 0024: Continuous Learning Engine, Capability Registry & Persistent Campaigns

CREATE TABLE IF NOT EXISTS learning_experiences (
    experience_id TEXT PRIMARY KEY CHECK (length(trim(experience_id)) > 0),
    idempotency_key TEXT NOT NULL UNIQUE CHECK (length(trim(idempotency_key)) > 0),
    task_id TEXT NOT NULL CHECK (length(trim(task_id)) > 0),
    run_id TEXT,
    retrospective_id TEXT,
    campaign_id TEXT,
    campaign_task_id TEXT,
    department TEXT NOT NULL DEFAULT 'orchestration' CHECK (length(trim(department)) > 0),
    agent_ids_json TEXT NOT NULL DEFAULT '[]' CHECK (json_valid(agent_ids_json)),
    provider_id TEXT,
    model_id TEXT,
    classification TEXT NOT NULL CHECK (
        classification IN ('SUCCESSFUL', 'FAILED', 'RECOVERED', 'UNVERIFIED', 'PARTIAL')
    ),
    task_status TEXT NOT NULL CHECK (length(trim(task_status)) > 0),
    qa_status TEXT NOT NULL DEFAULT 'UNKNOWN',
    capability_tags_json TEXT NOT NULL DEFAULT '[]' CHECK (json_valid(capability_tags_json)),
    tools_used_json TEXT NOT NULL DEFAULT '[]' CHECK (json_valid(tools_used_json)),
    skills_invoked_json TEXT NOT NULL DEFAULT '[]' CHECK (json_valid(skills_invoked_json)),
    error_signatures_json TEXT NOT NULL DEFAULT '[]' CHECK (json_valid(error_signatures_json)),
    summary TEXT NOT NULL CHECK (length(trim(summary)) > 0),
    lessons_json TEXT NOT NULL DEFAULT '[]' CHECK (json_valid(lessons_json)),
    retry_count INTEGER NOT NULL DEFAULT 0 CHECK (retry_count >= 0),
    duration_ms INTEGER CHECK (duration_ms IS NULL OR duration_ms >= 0),
    total_tokens INTEGER CHECK (total_tokens IS NULL OR total_tokens >= 0),
    actual_cost_usd REAL CHECK (actual_cost_usd IS NULL OR actual_cost_usd >= 0.0),
    telemetry_status TEXT NOT NULL DEFAULT 'UNAVAILABLE_FROM_PROVIDER',
    artifact_ids_json TEXT NOT NULL DEFAULT '[]' CHECK (json_valid(artifact_ids_json)),
    evidence_ids_json TEXT NOT NULL DEFAULT '[]' CHECK (json_valid(evidence_ids_json)),
    created_at TEXT NOT NULL CHECK (length(trim(created_at)) > 0)
);

CREATE INDEX IF NOT EXISTS idx_learning_experiences_task
    ON learning_experiences (task_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_learning_experiences_class_dept
    ON learning_experiences (classification, department, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_learning_experiences_campaign
    ON learning_experiences (campaign_id, created_at DESC);

CREATE TABLE IF NOT EXISTS capabilities (
    capability_id TEXT PRIMARY KEY CHECK (length(trim(capability_id)) > 0),
    name TEXT NOT NULL CHECK (length(trim(name)) > 0),
    domain TEXT NOT NULL CHECK (length(trim(domain)) > 0),
    department TEXT NOT NULL CHECK (length(trim(department)) > 0),
    level INTEGER NOT NULL CHECK (level BETWEEN 1 AND 7),
    status TEXT NOT NULL CHECK (
        status IN (
            'UNKNOWN',
            'MISSING_SKILL',
            'MISSING_TOOL',
            'MISSING_MODEL_CAPABILITY',
            'IN_PROGRESS',
            'VERIFIED',
            'MASTERED',
            'NEEDS_REFRESH'
        )
    ),
    gap_reason TEXT NOT NULL DEFAULT 'NONE' CHECK (
        gap_reason IN ('NONE', 'SKILL_GAP', 'TOOL_GAP', 'MODEL_GAP', 'INSUFFICIENT_EVIDENCE')
    ),
    prerequisites_json TEXT NOT NULL DEFAULT '[]' CHECK (json_valid(prerequisites_json)),
    required_tools_json TEXT NOT NULL DEFAULT '[]' CHECK (json_valid(required_tools_json)),
    linked_skill_ids_json TEXT NOT NULL DEFAULT '[]' CHECK (json_valid(linked_skill_ids_json)),
    target_pass_rate REAL NOT NULL DEFAULT 0.8 CHECK (target_pass_rate > 0.0 AND target_pass_rate <= 1.0),
    baseline_score REAL CHECK (baseline_score IS NULL OR (baseline_score >= 0.0 AND baseline_score <= 1.0)),
    current_score REAL CHECK (current_score IS NULL OR (current_score >= 0.0 AND current_score <= 1.0)),
    transfer_score REAL CHECK (transfer_score IS NULL OR (transfer_score >= 0.0 AND transfer_score <= 1.0)),
    practice_count INTEGER NOT NULL DEFAULT 0 CHECK (practice_count >= 0),
    success_count INTEGER NOT NULL DEFAULT 0 CHECK (success_count >= 0),
    failure_count INTEGER NOT NULL DEFAULT 0 CHECK (failure_count >= 0),
    last_practiced_at TEXT,
    last_verified_at TEXT,
    evidence_summary TEXT NOT NULL DEFAULT '',
    updated_at TEXT NOT NULL CHECK (length(trim(updated_at)) > 0)
);

CREATE INDEX IF NOT EXISTS idx_capabilities_dept_level
    ON capabilities (department, level, status);

CREATE TABLE IF NOT EXISTS capability_assessments (
    assessment_id TEXT PRIMARY KEY CHECK (length(trim(assessment_id)) > 0),
    scope TEXT NOT NULL DEFAULT 'full_village' CHECK (length(trim(scope)) > 0),
    assessed_by TEXT NOT NULL CHECK (length(trim(assessed_by)) > 0),
    snapshot_json TEXT NOT NULL CHECK (json_valid(snapshot_json)),
    created_at TEXT NOT NULL CHECK (length(trim(created_at)) > 0)
);

CREATE TRIGGER IF NOT EXISTS trg_capability_assessments_no_update
BEFORE UPDATE ON capability_assessments
BEGIN
    SELECT RAISE(ABORT, 'capability_assessments is immutable');
END;

CREATE TRIGGER IF NOT EXISTS trg_capability_assessments_no_delete
BEFORE DELETE ON capability_assessments
BEGIN
    SELECT RAISE(ABORT, 'capability_assessments is immutable');
END;

CREATE TABLE IF NOT EXISTS learning_campaigns (
    campaign_id TEXT PRIMARY KEY CHECK (length(trim(campaign_id)) > 0),
    title TEXT NOT NULL CHECK (length(trim(title)) > 0),
    goal TEXT NOT NULL CHECK (length(trim(goal)) > 0),
    status TEXT NOT NULL CHECK (
        status IN (
            'PROPOSED',
            'APPROVED',
            'QUEUED',
            'RUNNING',
            'PAUSED',
            'WAITING_FOR_RESOURCES',
            'COMPLETED',
            'FAILED',
            'CANCELLED',
            'BLOCKED',
            'NEEDS_REVIEW'
        )
    ),
    target_departments_json TEXT NOT NULL DEFAULT '[]' CHECK (json_valid(target_departments_json)),
    target_capability_ids_json TEXT NOT NULL DEFAULT '[]' CHECK (json_valid(target_capability_ids_json)),
    limits_json TEXT NOT NULL CHECK (json_valid(limits_json)),
    checkpoint_json TEXT NOT NULL DEFAULT '{}' CHECK (json_valid(checkpoint_json)),
    progress_json TEXT NOT NULL DEFAULT '{}' CHECK (json_valid(progress_json)),
    pause_reason TEXT,
    approval_id TEXT,
    created_by TEXT NOT NULL CHECK (length(trim(created_by)) > 0),
    created_at TEXT NOT NULL CHECK (length(trim(created_at)) > 0),
    updated_at TEXT NOT NULL CHECK (length(trim(updated_at)) > 0),
    completed_at TEXT
);

CREATE INDEX IF NOT EXISTS idx_learning_campaigns_status
    ON learning_campaigns (status, updated_at DESC);

CREATE TABLE IF NOT EXISTS learning_campaign_tasks (
    campaign_task_id TEXT PRIMARY KEY CHECK (length(trim(campaign_task_id)) > 0),
    campaign_id TEXT NOT NULL REFERENCES learning_campaigns(campaign_id) ON DELETE CASCADE,
    wave_number INTEGER NOT NULL DEFAULT 1 CHECK (wave_number >= 1),
    sequence_index INTEGER NOT NULL CHECK (sequence_index >= 0),
    stage TEXT NOT NULL CHECK (
        stage IN ('RESEARCH', 'PRACTICE', 'TEST', 'REFLECT', 'EXTRACT', 'VERIFY', 'REUSE', 'TRANSFER')
    ),
    department TEXT NOT NULL CHECK (length(trim(department)) > 0),
    capability_id TEXT NOT NULL CHECK (length(trim(capability_id)) > 0),
    dedup_fingerprint TEXT NOT NULL CHECK (length(trim(dedup_fingerprint)) > 0),
    title TEXT NOT NULL CHECK (length(trim(title)) > 0),
    prompt TEXT NOT NULL CHECK (length(trim(prompt)) > 0),
    expected_outputs_json TEXT NOT NULL DEFAULT '[]' CHECK (json_valid(expected_outputs_json)),
    acceptance_criteria_json TEXT NOT NULL DEFAULT '[]' CHECK (json_valid(acceptance_criteria_json)),
    status TEXT NOT NULL CHECK (
        status IN (
            'PENDING',
            'RUNNING',
            'COMPLETED',
            'FAILED',
            'SKIPPED',
            'CANCELLED',
            'WAITING_FOR_RESOURCES'
        )
    ),
    attempt_count INTEGER NOT NULL DEFAULT 0 CHECK (attempt_count >= 0),
    runtime_task_id TEXT,
    experience_id TEXT,
    skill_id TEXT,
    outcome_summary TEXT NOT NULL DEFAULT '',
    tokens_used INTEGER CHECK (tokens_used IS NULL OR tokens_used >= 0),
    error_message TEXT,
    created_at TEXT NOT NULL CHECK (length(trim(created_at)) > 0),
    updated_at TEXT NOT NULL CHECK (length(trim(updated_at)) > 0),
    UNIQUE (campaign_id, dedup_fingerprint)
);

CREATE INDEX IF NOT EXISTS idx_learning_campaign_tasks_queue
    ON learning_campaign_tasks (campaign_id, status, wave_number, sequence_index);

CREATE TABLE IF NOT EXISTS skill_compatibility_matrix (
    skill_id TEXT NOT NULL CHECK (length(trim(skill_id)) > 0),
    skill_version TEXT NOT NULL CHECK (length(trim(skill_version)) > 0),
    provider_id TEXT NOT NULL CHECK (length(trim(provider_id)) > 0),
    model_id TEXT NOT NULL DEFAULT '*' CHECK (length(trim(model_id)) > 0),
    status TEXT NOT NULL CHECK (
        status IN ('COMPATIBLE', 'DEGRADED', 'INCOMPATIBLE', 'UNVERIFIED', 'BLOCKED_BY_ENVIRONMENT')
    ),
    notes TEXT NOT NULL DEFAULT '',
    last_verified_at TEXT,
    evidence_ref TEXT,
    PRIMARY KEY (skill_id, skill_version, provider_id, model_id)
);
