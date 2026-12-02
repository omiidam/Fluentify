-- Professional assessment intelligence: adaptive sessions, evidence metadata
-- and reusable evaluation caching. The existing level-test bank and client
-- engine stay authoritative for objective scoring and placement.

CREATE TABLE IF NOT EXISTS assessment_sessions (
    id          TEXT PRIMARY KEY,
    user_id     TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    purpose     TEXT NOT NULL DEFAULT 'placement',
    audience    TEXT NOT NULL DEFAULT 'adult',
    status      TEXT NOT NULL DEFAULT 'active'
                CHECK (status IN ('active','finished')),
    state       TEXT NOT NULL DEFAULT '{}',
    result      TEXT NOT NULL DEFAULT '{}',
    started_at  TEXT NOT NULL,
    updated_at  TEXT NOT NULL,
    finished_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_assessment_sessions_user
    ON assessment_sessions(user_id, started_at);

ALTER TABLE ai_assessments ADD COLUMN response_hash TEXT NOT NULL DEFAULT '';
ALTER TABLE ai_assessments ADD COLUMN session_id TEXT NOT NULL DEFAULT '';
ALTER TABLE ai_assessments ADD COLUMN prompt_version TEXT NOT NULL DEFAULT '';
ALTER TABLE ai_assessments ADD COLUMN schema_valid INTEGER NOT NULL DEFAULT 0;
ALTER TABLE ai_assessments ADD COLUMN validity TEXT NOT NULL DEFAULT 'sufficient';
ALTER TABLE ai_assessments ADD COLUMN input_tokens INTEGER NOT NULL DEFAULT 0;
ALTER TABLE ai_assessments ADD COLUMN output_tokens INTEGER NOT NULL DEFAULT 0;
ALTER TABLE ai_assessments ADD COLUMN latency_ms INTEGER NOT NULL DEFAULT 0;
ALTER TABLE ai_assessments ADD COLUMN calls INTEGER NOT NULL DEFAULT 1;
ALTER TABLE ai_assessments ADD COLUMN feedback TEXT NOT NULL DEFAULT '{}';
CREATE INDEX IF NOT EXISTS idx_ai_assessments_hash
    ON ai_assessments(response_hash, target_level);

ALTER TABLE ai_usage ADD COLUMN assessment_id TEXT NOT NULL DEFAULT '';
ALTER TABLE ai_usage ADD COLUMN validity TEXT NOT NULL DEFAULT '';
ALTER TABLE ai_usage ADD COLUMN schema_valid INTEGER NOT NULL DEFAULT 0;
