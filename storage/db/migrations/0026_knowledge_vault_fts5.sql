-- Migration 0026: Full-text FTS5 BM25 search index for knowledge_entries (P18.16).
CREATE VIRTUAL TABLE IF NOT EXISTS knowledge_fts USING fts5(
    knowledge_id UNINDEXED,
    title,
    tags_json,
    metadata_json,
    content_markdown,
    department,
    category,
    tokenize='unicode61 remove_diacritics 2'
);

CREATE TRIGGER IF NOT EXISTS trg_knowledge_entries_fts_ai
AFTER INSERT ON knowledge_entries
BEGIN
    INSERT INTO knowledge_fts (
        knowledge_id, title, tags_json, metadata_json, content_markdown, department, category
    ) VALUES (
        new.knowledge_id, new.title, new.tags_json, new.metadata_json,
        new.content_markdown, new.department, new.category
    );
END;

CREATE TRIGGER IF NOT EXISTS trg_knowledge_entries_fts_ad
AFTER DELETE ON knowledge_entries
BEGIN
    DELETE FROM knowledge_fts WHERE knowledge_id = old.knowledge_id;
END;

CREATE TRIGGER IF NOT EXISTS trg_knowledge_entries_fts_au
AFTER UPDATE ON knowledge_entries
BEGIN
    DELETE FROM knowledge_fts WHERE knowledge_id = old.knowledge_id;
    INSERT INTO knowledge_fts (
        knowledge_id, title, tags_json, metadata_json, content_markdown, department, category
    ) VALUES (
        new.knowledge_id, new.title, new.tags_json, new.metadata_json,
        new.content_markdown, new.department, new.category
    );
END;

DELETE FROM knowledge_fts;
INSERT INTO knowledge_fts (
    knowledge_id, title, tags_json, metadata_json, content_markdown, department, category
)
SELECT knowledge_id, title, tags_json, metadata_json, content_markdown, department, category
FROM knowledge_entries;
