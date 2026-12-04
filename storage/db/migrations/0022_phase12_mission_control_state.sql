-- AI Village Schema Migration 0022: Phase 12 Mission Control API & UI State
-- Adds non-secret app_settings and notification_reads tracking without altering historical tables.

CREATE TABLE IF NOT EXISTS app_settings (
    setting_key TEXT PRIMARY KEY CHECK (length(trim(setting_key)) >= 2),
    value_json TEXT NOT NULL CHECK (json_valid(value_json)),
    updated_by TEXT NOT NULL CHECK (length(trim(updated_by)) > 0),
    updated_at TEXT NOT NULL CHECK (length(trim(updated_at)) > 0)
);

CREATE TABLE IF NOT EXISTS notification_reads (
    notification_id TEXT PRIMARY KEY REFERENCES notifications(notification_id) ON DELETE RESTRICT,
    read_by TEXT NOT NULL CHECK (length(trim(read_by)) > 0),
    read_at TEXT NOT NULL CHECK (length(trim(read_at)) > 0)
);
