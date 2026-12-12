-- Market: bought chat tokens and purchase orders.
-- Daily free chat stays in chat_usage. Bought tokens sit in token_grants.
-- One bought spend writes one token_spend row. No client can grant tokens.
CREATE TABLE IF NOT EXISTS token_grants (
    id         TEXT PRIMARY KEY,
    owner      TEXT NOT NULL,
    tokens     INTEGER NOT NULL DEFAULT 0 CHECK (tokens >= 0),
    granted_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_token_grants_owner ON token_grants(owner);
CREATE TABLE IF NOT EXISTS token_spend (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    owner    TEXT NOT NULL,
    day      TEXT NOT NULL,
    spent_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_token_spend_owner ON token_spend(owner);
CREATE TABLE IF NOT EXISTS purchase_orders (
    id          TEXT PRIMARY KEY,
    user_id     TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    kind        TEXT NOT NULL CHECK (kind IN ('subscription','token_pack')),
    pack_tokens INTEGER NOT NULL DEFAULT 0,
    price_toman INTEGER NOT NULL DEFAULT 0,
    currency    TEXT NOT NULL DEFAULT 'TOMAN',
    status      TEXT NOT NULL DEFAULT 'pending_payment'
                CHECK (status IN ('pending_payment','paid','failed','cancelled')),
    provider    TEXT NOT NULL DEFAULT '',
    provider_ref TEXT NOT NULL DEFAULT '',
    created_at  TEXT NOT NULL,
    updated_at  TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_purchase_orders_user ON purchase_orders(user_id);
