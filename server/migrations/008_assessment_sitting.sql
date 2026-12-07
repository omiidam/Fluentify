-- One evaluation per finished sitting, stored against the account (or the
-- installer's anonymous sync key) that sat it. The level is Python's: the row
-- keeps the engine's recomputed result, the model's notes about the same
-- evidence, whether the two agreed, and the study plan that was generated from
-- it. A retake writes a new row; resubmitting identical evidence reuses the row
-- it already wrote.

CREATE TABLE IF NOT EXISTS assessment_evaluations (
    id                 TEXT PRIMARY KEY,
    owner_key          TEXT NOT NULL,
    assessment_id      TEXT NOT NULL,
    evaluation_version TEXT NOT NULL,
    level              TEXT,
    status             TEXT NOT NULL DEFAULT 'provisional'
                       CHECK (status IN ('confirmed','provisional','insufficient')),
    evidence_hash      TEXT NOT NULL DEFAULT '',
    engine_result      TEXT NOT NULL DEFAULT '{}',
    model_result       TEXT NOT NULL DEFAULT '{}',
    agreement          INTEGER NOT NULL DEFAULT 1,
    disagreement       TEXT NOT NULL DEFAULT '',
    drift              TEXT NOT NULL DEFAULT '',
    model              TEXT NOT NULL DEFAULT '',
    input_tokens       INTEGER NOT NULL DEFAULT 0,
    output_tokens      INTEGER NOT NULL DEFAULT 0,
    created_at         TEXT NOT NULL,
    updated_at         TEXT NOT NULL
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_assessment_evaluations_owner
    ON assessment_evaluations(owner_key, assessment_id, evaluation_version);
CREATE INDEX IF NOT EXISTS idx_assessment_evaluations_created
    ON assessment_evaluations(owner_key, created_at);
