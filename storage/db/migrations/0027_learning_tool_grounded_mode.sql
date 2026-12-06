-- AI Village Schema Migration 0027: Track execution evidence mode (single_turn_synthesis vs tool_grounded)

ALTER TABLE learning_experiences
    ADD COLUMN execution_evidence_mode TEXT NOT NULL DEFAULT 'single_turn_synthesis'
    CHECK (execution_evidence_mode IN ('single_turn_synthesis', 'tool_grounded'));

ALTER TABLE learning_campaign_tasks
    ADD COLUMN execution_evidence_mode TEXT NOT NULL DEFAULT 'single_turn_synthesis'
    CHECK (execution_evidence_mode IN ('single_turn_synthesis', 'tool_grounded'));

CREATE INDEX IF NOT EXISTS idx_learning_experiences_evidence_mode
    ON learning_experiences (execution_evidence_mode, created_at DESC);
