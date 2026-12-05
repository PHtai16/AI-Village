-- Rollback Script for Migration 0024: Continuous Learning Engine
-- Execute only with explicit human_operator approval after backing up .runtime/ai_village.db.

DROP TABLE IF EXISTS skill_compatibility_matrix;
DROP TABLE IF EXISTS learning_campaign_tasks;
DROP TABLE IF EXISTS learning_campaigns;
DROP TRIGGER IF EXISTS trg_capability_assessments_no_delete;
DROP TRIGGER IF EXISTS trg_capability_assessments_no_update;
DROP TABLE IF EXISTS capability_assessments;
DROP TABLE IF EXISTS capabilities;
DROP TABLE IF EXISTS learning_experiences;
DELETE FROM schema_migrations WHERE version = 24;
