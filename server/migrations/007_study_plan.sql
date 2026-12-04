-- The study plan a learner was given, and the assessment evaluation that
-- produced it. One row per (owner, assessment, evaluation version): a retake
-- writes a new row, an unchanged evaluation never writes a second one, and the
-- deterministic plan is never stored because it is free to rebuild.
--
-- owner_key is "user:<id>" for an account or "device:<key>" for the page's
-- own anonymous install key, which is the identity the offline page already
-- uses for its quest sync. No other personal data is stored here.

CREATE TABLE IF NOT EXISTS study_plans (
    id                 TEXT PRIMARY KEY,
    owner_key          TEXT NOT NULL,
    assessment_id      TEXT NOT NULL,
    evaluation_version TEXT NOT NULL,
    level              TEXT NOT NULL,
    fingerprint        TEXT NOT NULL DEFAULT '',
    source             TEXT NOT NULL DEFAULT 'deepseek',
    model              TEXT NOT NULL DEFAULT '',
    plan               TEXT NOT NULL,
    input_tokens       INTEGER NOT NULL DEFAULT 0,
    output_tokens      INTEGER NOT NULL DEFAULT 0,
    created_at         TEXT NOT NULL,
    updated_at         TEXT NOT NULL
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_study_plans_owner_assessment
    ON study_plans(owner_key, assessment_id, evaluation_version);
