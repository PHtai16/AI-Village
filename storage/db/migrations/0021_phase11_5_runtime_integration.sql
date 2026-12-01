-- AI Village Schema Migration 0021: Phase 11.5 Application Integration & Runtime Readiness
-- Extends connections with non-secret EngineConnectionRef fields, adds monotonic fencing_token
-- and heartbeat timestamps to scheduler_execution_leases, adds atomic resource_budget_reservations,
-- and adds process_learning_handoff_reconciliations (preserving 0020 append-only triggers).

-- 1. Extend connections table for full EngineConnectionRef persistence (never raw secrets).
ALTER TABLE connections ADD COLUMN adapter_id TEXT;
ALTER TABLE connections ADD COLUMN display_name TEXT;
ALTER TABLE connections ADD COLUMN account_ref TEXT;
ALTER TABLE connections ADD COLUMN endpoint_url TEXT;
ALTER TABLE connections ADD COLUMN enabled INTEGER NOT NULL DEFAULT 1 CHECK (enabled IN (0, 1));
ALTER TABLE connections ADD COLUMN priority INTEGER NOT NULL DEFAULT 100 CHECK (priority >= 0 AND priority <= 10000);
ALTER TABLE connections ADD COLUMN quota_scope_note TEXT NOT NULL DEFAULT 'unknown' CHECK (
    quota_scope_note IN ('unknown', 'project_shared', 'account_shared', 'connection_scoped')
);

CREATE INDEX IF NOT EXISTS idx_connections_enabled_priority
    ON connections (provider_id, enabled, priority ASC, connection_id ASC);

-- 2. Extend scheduler_execution_leases with monotonic fencing_token and heartbeat tracking.
ALTER TABLE scheduler_execution_leases ADD COLUMN fencing_token INTEGER NOT NULL DEFAULT 1 CHECK (fencing_token >= 1);
ALTER TABLE scheduler_execution_leases ADD COLUMN last_heartbeat_at TEXT;

CREATE INDEX IF NOT EXISTS idx_sched_lease_fencing
    ON scheduler_execution_leases (task_id, lease_id, fencing_token DESC);

CREATE TABLE IF NOT EXISTS scheduler_fencing_sequence (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    current_token INTEGER NOT NULL DEFAULT 0 CHECK (current_token >= 0)
);

INSERT OR IGNORE INTO scheduler_fencing_sequence (id, current_token)
SELECT 1, COALESCE(MAX(fencing_token), 0)
FROM scheduler_execution_leases;

-- 3. Atomic pre-execution resource budget/quota reservations (BEGIN IMMEDIATE concurrency safety).
CREATE TABLE IF NOT EXISTS resource_budget_reservations (
    reservation_id TEXT PRIMARY KEY CHECK (
        reservation_id GLOB 'bres_*' AND length(trim(reservation_id)) >= 9
    ),
    task_id TEXT NOT NULL REFERENCES tasks(task_id) ON DELETE RESTRICT,
    run_id TEXT REFERENCES runs(run_id) ON DELETE RESTRICT,
    step_id TEXT NOT NULL DEFAULT 'run' CHECK (length(trim(step_id)) > 0),
    scope_kind TEXT NOT NULL CHECK (
        scope_kind IN ('TASK', 'PROJECT', 'CONNECTION', 'QUOTA_BUCKET', 'PROVIDER_MODEL')
    ),
    scope_ref TEXT NOT NULL CHECK (length(trim(scope_ref)) > 0),
    provider_id TEXT,
    connection_id TEXT,
    quota_bucket_key TEXT,
    estimated_cost_usd REAL CHECK (estimated_cost_usd IS NULL OR estimated_cost_usd >= 0.0),
    estimated_tokens INTEGER CHECK (estimated_tokens IS NULL OR estimated_tokens >= 0),
    quota_units_reserved INTEGER NOT NULL DEFAULT 0 CHECK (quota_units_reserved >= 0),
    status TEXT NOT NULL CHECK (status IN ('ACTIVE', 'RECONCILED', 'RELEASED', 'EXPIRED')),
    idempotency_key TEXT,
    reconciled_ledger_id TEXT,
    created_at TEXT NOT NULL CHECK (length(trim(created_at)) > 0),
    updated_at TEXT NOT NULL CHECK (length(trim(updated_at)) > 0)
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_budget_res_active_unique
    ON resource_budget_reservations (task_id, COALESCE(run_id, ''), step_id, scope_kind, scope_ref)
    WHERE status = 'ACTIVE';

CREATE INDEX IF NOT EXISTS idx_budget_res_scope_status
    ON resource_budget_reservations (scope_kind, scope_ref, status);

CREATE INDEX IF NOT EXISTS idx_budget_res_task_run
    ON resource_budget_reservations (task_id, run_id, status);

-- 4. Process learning handoff reconciliations (preserves 0020 append-only process_learning_handoffs triggers).
CREATE TABLE IF NOT EXISTS process_learning_handoff_reconciliations (
    reconciliation_id TEXT PRIMARY KEY CHECK (
        reconciliation_id GLOB 'phrec_*' AND length(trim(reconciliation_id)) >= 10
    ),
    handoff_id TEXT NOT NULL UNIQUE REFERENCES process_learning_handoffs(handoff_id) ON DELETE RESTRICT,
    task_id TEXT NOT NULL REFERENCES tasks(task_id) ON DELETE RESTRICT,
    run_id TEXT REFERENCES runs(run_id) ON DELETE RESTRICT,
    retrospective_id TEXT REFERENCES task_retrospectives(retrospective_id) ON DELETE RESTRICT,
    status TEXT NOT NULL CHECK (status IN ('RECONCILED', 'FAILED')),
    note TEXT,
    reconciled_at TEXT NOT NULL CHECK (length(trim(reconciled_at)) > 0),
    CHECK ((status = 'RECONCILED' AND retrospective_id IS NOT NULL) OR status = 'FAILED')
);

CREATE INDEX IF NOT EXISTS idx_phrec_task_status
    ON process_learning_handoff_reconciliations (task_id, status, reconciled_at DESC);
