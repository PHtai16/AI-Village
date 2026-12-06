-- Persist operator-selected model IDs (JSON string array) per provider connection.
ALTER TABLE connections ADD COLUMN enabled_models_json TEXT NOT NULL DEFAULT '[]';
