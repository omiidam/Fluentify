-- Fluentify central service, schema 1.
-- SQLite is the existing storage style of the project (kbchat, quest_sync),
-- so the authority lives in one file rather than adding a database server.
-- WAL and foreign keys are enabled by server/db.py on every connection.

CREATE TABLE IF NOT EXISTS schema_migrations (
    version     INTEGER PRIMARY KEY,
    applied_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);

CREATE TABLE IF NOT EXISTS users (
    id              TEXT PRIMARY KEY,
    username        TEXT NOT NULL UNIQUE COLLATE NOCASE,
    email           TEXT NOT NULL UNIQUE COLLATE NOCASE,
    name            TEXT NOT NULL,
    age             INTEGER,
    audience        TEXT NOT NULL CHECK (audience IN ('adult','kids')),
    status          TEXT NOT NULL DEFAULT 'active'
                    CHECK (status IN ('active','unverified','suspended','disabled','deleted')),
    email_verified  INTEGER NOT NULL DEFAULT 0,
    password_hash   TEXT NOT NULL,
    created_at      TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
    updated_at      TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
    deleted_at      TEXT,
    last_login_at   TEXT
);
CREATE INDEX IF NOT EXISTS idx_users_status ON users(status);

CREATE TABLE IF NOT EXISTS admins (
    id              TEXT PRIMARY KEY,
    email           TEXT NOT NULL UNIQUE COLLATE NOCASE,
    name            TEXT NOT NULL,
    password_hash   TEXT NOT NULL,
    role            TEXT NOT NULL,
    status          TEXT NOT NULL DEFAULT 'active'
                    CHECK (status IN ('active','disabled')),
    totp_secret     TEXT,
    created_at      TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
    updated_at      TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);

CREATE TABLE IF NOT EXISTS sessions (
    id              TEXT PRIMARY KEY,
    user_id         TEXT REFERENCES users(id) ON DELETE CASCADE,
    admin_id        TEXT REFERENCES admins(id) ON DELETE CASCADE,
    refresh_hash    TEXT NOT NULL UNIQUE,
    device_id       TEXT,
    device_label    TEXT,
    platform        TEXT,
    ip              TEXT,
    user_agent      TEXT,
    created_at      TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
    last_seen_at    TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
    expires_at      TEXT NOT NULL,
    revoked_at      TEXT,
    rotated_from    TEXT,
    CHECK (user_id IS NOT NULL OR admin_id IS NOT NULL)
);
CREATE INDEX IF NOT EXISTS idx_sessions_user ON sessions(user_id, revoked_at);
CREATE INDEX IF NOT EXISTS idx_sessions_admin ON sessions(admin_id, revoked_at);

CREATE TABLE IF NOT EXISTS one_time_tokens (
    id          TEXT PRIMARY KEY,
    user_id     TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    purpose     TEXT NOT NULL CHECK (purpose IN ('reset','verify')),
    token_hash  TEXT NOT NULL UNIQUE,
    expires_at  TEXT NOT NULL,
    used_at     TEXT,
    created_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);

CREATE TABLE IF NOT EXISTS subscriptions (
    user_id         TEXT PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    plan            TEXT NOT NULL DEFAULT 'free',
    status          TEXT NOT NULL DEFAULT 'active'
                    CHECK (status IN ('active','trialing','past_due','canceled','none')),
    current_period_end TEXT,
    updated_at      TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);

CREATE TABLE IF NOT EXISTS config_versions (
    id          TEXT PRIMARY KEY,
    version     INTEGER NOT NULL UNIQUE,
    document    TEXT NOT NULL,
    status      TEXT NOT NULL DEFAULT 'draft'
                CHECK (status IN ('draft','published','retired')),
    notes       TEXT,
    created_by  TEXT REFERENCES admins(id),
    created_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
    published_at TEXT
);

CREATE TABLE IF NOT EXISTS settings (
    key         TEXT PRIMARY KEY,
    value       TEXT NOT NULL,
    updated_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);

CREATE TABLE IF NOT EXISTS feature_flags (
    key             TEXT PRIMARY KEY,
    description     TEXT NOT NULL DEFAULT '',
    enabled         INTEGER NOT NULL DEFAULT 0,
    platforms       TEXT NOT NULL DEFAULT '["web","android"]',
    min_version     TEXT,
    audiences       TEXT NOT NULL DEFAULT '["adult","kids"]',
    rollout_percent INTEGER NOT NULL DEFAULT 100 CHECK (rollout_percent BETWEEN 0 AND 100),
    status          TEXT NOT NULL DEFAULT 'published'
                    CHECK (status IN ('draft','published','retired')),
    version         INTEGER NOT NULL DEFAULT 1,
    updated_by      TEXT REFERENCES admins(id),
    updated_at      TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);

CREATE TABLE IF NOT EXISTS announcements (
    id          TEXT PRIMARY KEY,
    message_en  TEXT NOT NULL,
    message_fa  TEXT NOT NULL DEFAULT '',
    severity    TEXT NOT NULL DEFAULT 'info'
                CHECK (severity IN ('info','notice','warning','maintenance','update')),
    audience    TEXT NOT NULL DEFAULT 'all'
                CHECK (audience IN ('all','adult','kids')),
    platforms   TEXT NOT NULL DEFAULT '["web","android"]',
    priority    INTEGER NOT NULL DEFAULT 0,
    starts_at   TEXT,
    ends_at     TEXT,
    active      INTEGER NOT NULL DEFAULT 1,
    created_by  TEXT REFERENCES admins(id),
    created_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
    updated_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);

CREATE TABLE IF NOT EXISTS releases (
    id              TEXT PRIMARY KEY,
    platform        TEXT NOT NULL DEFAULT 'android' CHECK (platform IN ('android','web')),
    channel         TEXT NOT NULL DEFAULT 'stable'
                    CHECK (channel IN ('development','beta','stable')),
    version_name    TEXT NOT NULL,
    version_code    INTEGER NOT NULL,
    minimum_version TEXT NOT NULL DEFAULT '1.0.0',
    update_policy   TEXT NOT NULL DEFAULT 'optional'
                    CHECK (update_policy IN ('optional','recommended','required')),
    notes_en        TEXT NOT NULL DEFAULT '',
    notes_fa        TEXT NOT NULL DEFAULT '',
    status          TEXT NOT NULL DEFAULT 'draft'
                    CHECK (status IN ('draft','published','retired')),
    download_url    TEXT,
    file_size       INTEGER,
    sha256          TEXT,
    signing_sha256  TEXT,
    released_at     TEXT,
    created_by      TEXT REFERENCES admins(id),
    created_at      TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);

CREATE TABLE IF NOT EXISTS content_packages (
    id              TEXT PRIMARY KEY,
    version         INTEGER NOT NULL,
    category        TEXT NOT NULL,
    target_app_version TEXT,
    audience        TEXT NOT NULL DEFAULT 'all'
                    CHECK (audience IN ('all','adult','kids')),
    levels          TEXT NOT NULL DEFAULT '[]',
    size            INTEGER NOT NULL,
    manifest        TEXT NOT NULL,
    sha256          TEXT NOT NULL,
    status          TEXT NOT NULL DEFAULT 'published'
                    CHECK (status IN ('draft','review','approved','published','retired')),
    storage_path    TEXT NOT NULL,
    published_at    TEXT,
    created_by      TEXT REFERENCES admins(id),
    created_at      TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
    UNIQUE (category, version)
);

CREATE TABLE IF NOT EXISTS sync_records (
    user_id     TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    collection  TEXT NOT NULL,
    record_id   TEXT NOT NULL,
    data        TEXT,
    client_updated_at TEXT NOT NULL DEFAULT '1970-01-01T00:00:00Z',
    updated_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
    revision    INTEGER NOT NULL DEFAULT 1,
    deleted     INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (user_id, collection, record_id)
);
CREATE INDEX IF NOT EXISTS idx_sync_rev ON sync_records(user_id, revision);

CREATE TABLE IF NOT EXISTS sync_events (
    user_id     TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    event_id    TEXT NOT NULL,
    kind        TEXT NOT NULL,
    payload     TEXT NOT NULL,
    client_ts   TEXT NOT NULL DEFAULT '',
    received_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
    PRIMARY KEY (user_id, event_id)
);
CREATE INDEX IF NOT EXISTS idx_sync_events_user ON sync_events(user_id, received_at);

CREATE TABLE IF NOT EXISTS auth_attempts (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    identifier  TEXT NOT NULL,
    ip          TEXT NOT NULL DEFAULT '',
    action      TEXT NOT NULL,
    created_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);
CREATE INDEX IF NOT EXISTS idx_attempts ON auth_attempts(identifier, action, created_at);

CREATE TABLE IF NOT EXISTS audit_logs (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    actor_id    TEXT,
    actor_email TEXT,
    action      TEXT NOT NULL,
    target      TEXT,
    meta        TEXT NOT NULL DEFAULT '{}',
    ip          TEXT,
    created_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);
CREATE INDEX IF NOT EXISTS idx_audit_created ON audit_logs(created_at);
