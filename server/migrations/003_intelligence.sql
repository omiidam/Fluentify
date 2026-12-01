-- Intelligence layer: retrieval index, usage ledger, conversations, alerts,
-- assessment evaluations and confirmed administrative actions.

CREATE TABLE IF NOT EXISTS knowledge_docs (
    id                  TEXT PRIMARY KEY,
    domain              TEXT NOT NULL,            -- application|educational|business|code
    title               TEXT NOT NULL,
    topic               TEXT NOT NULL DEFAULT '',
    levels              TEXT NOT NULL DEFAULT '[]',
    audience            TEXT NOT NULL DEFAULT 'all',
    language            TEXT NOT NULL DEFAULT 'en',
    source              TEXT NOT NULL,
    source_version      TEXT NOT NULL DEFAULT '1',
    review_status       TEXT NOT NULL DEFAULT 'approved',
    publication_status  TEXT NOT NULL DEFAULT 'published',
    content             TEXT NOT NULL,
    content_hash        TEXT NOT NULL,
    vector              TEXT NOT NULL DEFAULT '[]',
    updated_at          TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_knowledge_domain ON knowledge_docs(domain, publication_status);
CREATE UNIQUE INDEX IF NOT EXISTS idx_knowledge_source ON knowledge_docs(source, title);

CREATE VIRTUAL TABLE IF NOT EXISTS knowledge_fts USING fts5(
    doc_id UNINDEXED, title, content, tokenize='unicode61 remove_diacritics 2');

CREATE TABLE IF NOT EXISTS ai_usage (
    id              TEXT PRIMARY KEY,
    subject_type    TEXT NOT NULL,                -- user|admin
    subject_id      TEXT NOT NULL,
    mode            TEXT NOT NULL,
    operation       TEXT NOT NULL,
    model           TEXT NOT NULL,
    input_tokens    INTEGER NOT NULL DEFAULT 0,
    cached_tokens   INTEGER NOT NULL DEFAULT 0,
    output_tokens   INTEGER NOT NULL DEFAULT 0,
    tool_calls      INTEGER NOT NULL DEFAULT 0,
    latency_ms      INTEGER NOT NULL DEFAULT 0,
    estimated_cost  REAL NOT NULL DEFAULT 0,
    success         INTEGER NOT NULL DEFAULT 1,
    error_code      TEXT NOT NULL DEFAULT '',
    created_at      TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_ai_usage_subject ON ai_usage(subject_id, created_at);

CREATE TABLE IF NOT EXISTS ai_conversations (
    id          TEXT PRIMARY KEY,
    mode        TEXT NOT NULL,
    subject_id  TEXT NOT NULL,
    summary     TEXT NOT NULL DEFAULT '',
    created_at  TEXT NOT NULL,
    updated_at  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS ai_messages (
    id              TEXT PRIMARY KEY,
    conversation_id TEXT NOT NULL REFERENCES ai_conversations(id) ON DELETE CASCADE,
    role            TEXT NOT NULL,
    content         TEXT NOT NULL,
    citations       TEXT NOT NULL DEFAULT '[]',
    created_at      TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS ai_alerts (
    id          TEXT PRIMARY KEY,
    dedupe      TEXT NOT NULL UNIQUE,
    account_id  TEXT,
    category    TEXT NOT NULL,
    severity    TEXT NOT NULL,
    risk        INTEGER NOT NULL,
    evidence    TEXT NOT NULL DEFAULT '{}',
    status      TEXT NOT NULL DEFAULT 'open',
    created_at  TEXT NOT NULL,
    updated_at  TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_ai_alerts_status ON ai_alerts(status, severity, created_at);

CREATE TABLE IF NOT EXISTS ai_assessments (
    id              TEXT PRIMARY KEY,
    user_id         TEXT NOT NULL,
    task            TEXT NOT NULL,
    response        TEXT NOT NULL,
    target_level    TEXT NOT NULL,
    rubric_source   TEXT NOT NULL,
    result          TEXT NOT NULL,
    engine_level    TEXT NOT NULL,
    human_review    INTEGER NOT NULL DEFAULT 0,
    model           TEXT NOT NULL,
    created_at      TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_ai_assessments_user ON ai_assessments(user_id, created_at);

CREATE TABLE IF NOT EXISTS ai_actions (
    id          TEXT PRIMARY KEY,
    admin_id    TEXT NOT NULL,
    action      TEXT NOT NULL,
    payload     TEXT NOT NULL,
    preview     TEXT NOT NULL,
    token_hash  TEXT NOT NULL,
    status      TEXT NOT NULL DEFAULT 'prepared',
    created_at  TEXT NOT NULL,
    expires_at  TEXT NOT NULL,
    executed_at TEXT,
    result      TEXT NOT NULL DEFAULT '{}'
);
CREATE INDEX IF NOT EXISTS idx_ai_actions_status ON ai_actions(status, created_at);

CREATE TABLE IF NOT EXISTS payments (
    id              TEXT PRIMARY KEY,
    user_id         TEXT REFERENCES users(id) ON DELETE SET NULL,
    provider        TEXT NOT NULL DEFAULT '',
    provider_ref    TEXT NOT NULL DEFAULT '',
    amount          INTEGER NOT NULL DEFAULT 0,   -- minor units
    currency        TEXT NOT NULL DEFAULT 'IRR',
    status          TEXT NOT NULL DEFAULT 'pending'
                    CHECK (status IN ('pending','paid','failed','refunded','duplicate','unmatched')),
    description     TEXT NOT NULL DEFAULT '',
    created_at      TEXT NOT NULL,
    UNIQUE (provider, provider_ref)
);

INSERT OR IGNORE INTO feature_flags(key, description, enabled, platforms,
    audiences, rollout_percent, status, subscription_required, updated_at)
VALUES ('ai_learning', 'Server-hosted learning intelligence (adults)', 1,
        '["web","android"]', '["adult"]', 100, 'published', 0,
        strftime('%Y-%m-%dT%H:%M:%fZ','now'));
