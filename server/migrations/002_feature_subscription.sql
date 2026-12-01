-- A feature flag may be restricted to accounts with a paid entitlement.
-- Existing flags stay available to everyone.
ALTER TABLE feature_flags
    ADD COLUMN subscription_required INTEGER NOT NULL DEFAULT 0;
