-- Per-interaction token budget diagnostics. A user interaction may contain
-- several model calls; all rows share interaction_id and cumulative totals.

ALTER TABLE ai_usage ADD COLUMN interaction_id TEXT NOT NULL DEFAULT '';
ALTER TABLE ai_usage ADD COLUMN input_estimate INTEGER NOT NULL DEFAULT 0;
ALTER TABLE ai_usage ADD COLUMN output_estimate INTEGER NOT NULL DEFAULT 0;
ALTER TABLE ai_usage ADD COLUMN input_remaining INTEGER NOT NULL DEFAULT 0;
ALTER TABLE ai_usage ADD COLUMN output_remaining INTEGER NOT NULL DEFAULT 0;
ALTER TABLE ai_usage ADD COLUMN local_hits INTEGER NOT NULL DEFAULT 0;
ALTER TABLE ai_usage ADD COLUMN fallback_reason TEXT NOT NULL DEFAULT '';
ALTER TABLE ai_usage ADD COLUMN budget_violation INTEGER NOT NULL DEFAULT 0;
CREATE INDEX IF NOT EXISTS idx_ai_usage_interaction
    ON ai_usage(interaction_id);
