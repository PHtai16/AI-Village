-- AI Village Schema Migration 0023: Versioned Flow Library & 2-Ledger Learning

CREATE TABLE IF NOT EXISTS workflow_templates (
    flow_id TEXT PRIMARY KEY CHECK (length(trim(flow_id)) > 0),
    name TEXT NOT NULL CHECK (length(trim(name)) > 0),
    description TEXT NOT NULL DEFAULT '',
    active_version_id TEXT,
    source_task_id TEXT,
    created_by TEXT NOT NULL CHECK (length(trim(created_by)) > 0),
    created_at TEXT NOT NULL CHECK (length(trim(created_at)) > 0),
    updated_at TEXT NOT NULL CHECK (length(trim(updated_at)) > 0)
);

CREATE TABLE IF NOT EXISTS workflow_versions (
    version_id TEXT PRIMARY KEY CHECK (length(trim(version_id)) > 0),
    flow_id TEXT NOT NULL REFERENCES workflow_templates(flow_id) ON DELETE CASCADE,
    version TEXT NOT NULL CHECK (length(trim(version)) > 0),
    status TEXT NOT NULL CHECK (status IN ('DRAFT', 'TESTING', 'VERIFIED', 'ACTIVE', 'ARCHIVED')),
    parent_version_id TEXT,
    steps_json TEXT NOT NULL CHECK (json_valid(steps_json)),
    changelog TEXT NOT NULL DEFAULT '',
    metrics_json TEXT NOT NULL DEFAULT '{}' CHECK (json_valid(metrics_json)),
    risk_level TEXT NOT NULL DEFAULT 'LOW' CHECK (risk_level IN ('LOW', 'MEDIUM', 'HIGH')),
    created_by TEXT NOT NULL CHECK (length(trim(created_by)) > 0),
    created_at TEXT NOT NULL CHECK (length(trim(created_at)) > 0),
    UNIQUE (flow_id, version)
);

CREATE INDEX IF NOT EXISTS idx_workflow_versions_flow_created
    ON workflow_versions (flow_id, created_at DESC);

CREATE TABLE IF NOT EXISTS learning_ledgers (
    entry_id TEXT PRIMARY KEY CHECK (length(trim(entry_id)) > 0),
    ledger_kind TEXT NOT NULL CHECK (ledger_kind IN ('TECHNICAL_ERROR', 'QUALITY_FEEDBACK')),
    task_id TEXT,
    flow_id TEXT,
    step_id TEXT,
    role_or_skill TEXT NOT NULL DEFAULT '',
    error_tag TEXT NOT NULL CHECK (length(trim(error_tag)) > 0),
    payload_json TEXT NOT NULL CHECK (json_valid(payload_json)),
    promoted_rule_text TEXT,
    created_by TEXT NOT NULL CHECK (length(trim(created_by)) > 0),
    created_at TEXT NOT NULL CHECK (length(trim(created_at)) > 0)
);

CREATE INDEX IF NOT EXISTS idx_learning_ledgers_kind_tag
    ON learning_ledgers (ledger_kind, error_tag);
