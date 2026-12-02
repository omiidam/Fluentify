-- The number of model calls in an interaction is distinct from tool_calls.
ALTER TABLE ai_usage ADD COLUMN calls INTEGER NOT NULL DEFAULT 0;
