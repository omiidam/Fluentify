-- Subscription access: developer grants, product-level chat tokens and
-- upgrade requests.
--
-- Entitlement stays derived from `subscriptions` (one row per user, written
-- only by a verified server action) plus an explicit developer grant stored
-- here. No client value is ever trusted for a tier.

CREATE TABLE IF NOT EXISTS user_access_grants (
    user_id    TEXT NOT NULL,
    grant      TEXT NOT NULL CHECK (grant IN ('developer', 'premium')),
    granted_by TEXT NOT NULL DEFAULT '',
    granted_at TEXT NOT NULL,
    expires_at TEXT,
    PRIMARY KEY (user_id, grant)
);

-- One row per identity and reset day. `owner` is 'user:<id>' for a signed-in
-- account and 'device:<key>' for an install with no account, so the counter is
-- server-owned and cannot be edited from the page.
CREATE TABLE IF NOT EXISTS chat_usage (
    owner      TEXT NOT NULL,
    day        TEXT NOT NULL,
    used       INTEGER NOT NULL DEFAULT 0,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (owner, day)
);
CREATE INDEX IF NOT EXISTS idx_chat_usage_day ON chat_usage(day);

CREATE TABLE IF NOT EXISTS upgrade_requests (
    id         TEXT PRIMARY KEY,
    user_id    TEXT NOT NULL,
    note       TEXT NOT NULL DEFAULT '',
    status     TEXT NOT NULL DEFAULT 'open',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_upgrade_requests_user ON upgrade_requests(user_id);
