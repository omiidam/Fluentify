# Fluentify Intelligence

A small, server-side AI layer around Fluentify. It is **not** a replacement for
the offline learner chatbot, and the browser/APK never talk to the LLM provider.

## 1. Verified ArvanCloud AI contract

Checked against ArvanCloud's AIaaS documentation on **2026-12-01**
(`docs.arvancloud.ir/.../aiaas/api-usage`, `.../aiaas/examples/openai`).

| Item | Verified value |
|---|---|
| Provider | ArvanCloud AI (AIaaS) |
| Endpoint base | `https://api.arvancloudai.ir/v1` (live-verified) |
| Chat route | `<endpoint>/chat/completions` → `/v1/chat/completions` |
| Method | `POST` |
| Authentication | `Authorization: apikey <gateway key>` (`Bearer` also accepted by the gateway) |
| Body | OpenAI-shaped: `model`, `messages`, `max_tokens`, `temperature` |
| Response | `choices[0].message.content`; `usage.prompt_tokens` / `completion_tokens` |
| Model identifier | `DeepSeek-V4-Flash` in `ARVAN_AI_MODEL` |
| SDK compatibility | OpenAI SDK is documented for AIaaS with a custom base URL |
| Streaming / native tools / `response_format` | **not documented** for AIaaS; disabled by default |

Streaming is deliberately **not implemented**: ArvanCloud's published AIaaS
contract shows non-streaming chat completions only. The adapter returns that
verified shape and never appends `/stream` or sends `stream: true` on an
assumption. If a controlled `ai-check` against the operator's endpoint proves
SSE support, add a streaming method behind an explicit capability flag rather
than changing the default request.

The adapter (`server/intelligence/provider.py`) appends `/chat/completions`
exactly once, sends the documented `apikey` header (not a guessed `Bearer`),
and only sends `response_format` or native tools when
`FLUENTIFY_AI_JSON_MODE=1` / `FLUENTIFY_AI_NATIVE_TOOLS=1` after a controlled
test proves support. Tools are therefore orchestrated server-side: the backend
selects and executes allowlisted Python tools, then sends compact evidence to
the model. This avoids depending on an unverified wire feature.

A live controlled call on **2026-12-02** with the deployed `sk-gw-…` gateway key
proved the working route is `https://api.arvancloudai.ir/v1/chat/completions`
with `Authorization: apikey` (and `Bearer` also returned 200). The supplied
`https://api.arvancloudai.ir/DeepSeek-V4-Flash` base returned 404 on every
candidate route, so the configured base is the **`/v1`** gateway base. The
adapter appends `/chat/completions` once; a full URL ending in
`/chat/completions` is used unchanged. The model returned
`model: DeepSeek-V4-Flash`.

Unrelated direct AIaaS endpoints can still be configured explicitly with
`ARVAN_AI_ENDPOINT`; the same adapter handles a model-specific endpoint base.

## 2. Configuration

```env
FLUENTIFY_AI_ENABLED=1
ARVAN_AI_API_KEY=replace_with_real_secret
ARVAN_AI_ENDPOINT=https://api.arvancloudai.ir/v1
ARVAN_AI_MODEL=DeepSeek-V4-Flash
FLUENTIFY_AI_TIMEOUT=45
FLUENTIFY_AI_DAILY_TOKENS=200000
FLUENTIFY_AI_CONTEXT_CHARS=6000
FLUENTIFY_AI_JSON_MODE=0
FLUENTIFY_AI_NATIVE_TOOLS=0
```

The key is read only by the Python process. It is never written to the page,
the APK, logs, usage rows, audit rows or error responses (the adapter redacts it
from provider errors). Missing credentials do not stop the service: AI routes
fall back to verified backend data.

**Where to paste the key:** put it in the project-root `.env` file (git-ignored,
created for you with a blank value) after `ARVAN_AI_API_KEY=`, or export the same
variable from the service manager. `server/config.py` reads `.env` with the
standard library; a real exported variable always takes precedence, so systemd
or container configuration is never overridden. Restart `webapp.py` afterwards.
`.env.example` contains only the blank placeholder and is the committed
reference. Do not put the key in `android/`, `web/`, the page, or any build
artifact.

The running service never attempts a request when the key is blank: the adapter
reports `not_configured` before opening a socket. Transport timeouts, 401/403,
429 and 5xx responses become safe typed errors; the key is redacted from every
message.

Connectivity check (private CLI, no HTTP endpoint):

```bash
python3 -m server.cli ai-check
python3 -m server.cli ai-index
```

`ai-check` sends a minimal non-sensitive prompt and prints model, latency and
token counts, or an actionable error code without the credential.

## 3. Modes and permissions

| Mode | Route | Who | Tools | Context |
|---|---|---|---|---|
| Learning Intelligence | `POST /api/v1/intelligence/learning/chat` | signed-in **adult** learner | dictionary, knowledge, own progress | educational only |
| Admin Copilot | `POST /api/v1/intelligence/admin/chat` | admin with `dashboard.read` | read-only admin tools filtered by permission | application/business |
| Developer Intelligence | `POST /api/v1/intelligence/developer/chat` | superadmin, non-production only | code map | code/architecture |
| Assessment Evaluator | `POST /api/v1/intelligence/assessment/evaluate` (learner) or `/assessment/admin/evaluate` (`users.read`) | learner / staff | rubric + CEFR | educational |

A learner request can never select admin tools: the tool registry checks the
mode, and each admin handler re-checks the permission of the authenticated
human. Kids accounts are refused by the learning route; staff views of kids
accounts are reduced to operational fields.

## 4. Knowledge + retrieval

`knowledge_docs` + `knowledge_fts` (SQLite FTS5) are built from:

* `docs/backend/README.md` and this document (application/code),
* `phrases.json`, `grammar.json`, `senses.json` (first 800 words),
  `level_test.json` (CEFR bands, skills, method, writing scale/rubric),
  `reading.json` (educational),
* curated business rules in `server/intelligence/knowledge.py`.

The spec suggested PostgreSQL + pgvector; this deployment deliberately stays on
the project's SQLite authority. Semantic ranking is a deterministic 128-dim
hashed token vector stored with each record, fused with FTS5 BM25 and title
matches. It is explainable and requires no embedding API or new service. Source
IDs, versions and audience metadata are preserved in every result; secrets are
stripped before indexing. Rebuild with `ai-index` after documentation changes.

Retrieval sends at most `FLUENTIFY_AI_CONTEXT_CHARS` characters of the top
results, and never sends the whole knowledge base, database or source tree.

## 5. Deterministic first

Python answers these without a model call:

* dictionary lookup (`what does X mean`) from `senses.json`,
* account/session/subscription counts and exact expiry windows,
* remaining subscription time, failed-login groups, payment ledger status,
* security risk scoring and alert creation,
* multiple-choice/objective assessment scoring (existing engine remains),
* config/release/content/flags reports.

The model is used for explanation, teaching, summarisation and rubric-based
writing feedback. If it is unavailable, the API returns verified facts with
`"ai": false` and the application continues normally.

## 6. Security detection

`security_intel.detect()` evaluates explainable rules and stores deduplicated
alerts (`ai_alerts`) with category, severity, risk score and evidence:

* repeated failed logins (15 min; admin logins score higher),
* one identifier from 3+ IPs (credential spraying),
* 10+ identifiers from one IP (enumeration),
* 8+ sessions for one account in 24h,
* repeated payment failures / stale pending payments,
* paid subscription past its period end (entitlement mismatch).

Alerts are triaged via `PATCH /api/v1/intelligence/admin/alerts/{id}`. The model
only summarises alert evidence; risk scores and detection are Python's.

## 7. Assessment

The existing `level_test.json` bank and browser assessment engine remain the
authority. The Python mirror in `server/intelligence/assessment_engine.py`
reproduces the approved rules without a model call: 60 objective items + five
writing tasks, A1–C1 route, core share ≥0.65 opens B2, B2 share ≥0.6 opens C1,
exact answer keys, the four-point writing rubric and the full-bank cutoffs
`[0.16, 0.34, 0.52, 0.7, 0.88]`. Pre-A1 is the below-cutoff band; C2 requires
evidence beyond the A1–C1 paper and is never claimed from this test alone.

Adaptive sessions (`/assessment/sessions`) store only compact state: normalized
answers, writing text, route and timestamps. Objective answers are marked in
Python and the learner can resume on another device. A short route still uses
full-bank denominators, so it cannot inflate a level. An unfinished or
unopened upper route returns `provisional` (or `insufficient`) with missing
evidence and no invented placement.

The writing evaluator receives only the target descriptor, the target writing
scale and the compact four-point rubric. Its budget mode asks for a short flat
JSON shape: four scores (0–5), optional exact evidence, level, confidence and
review flag. Python:

* rejects invented evidence (the excerpt must occur in the response),
* flags an evaluation with no verifiable evidence for human review,
* maps weighted criteria to a band and **caps it at the target**,
* keeps final placement with the assessment engine,
* returns a deterministic insufficient-evidence result without calling the
  model when the sample is too short,
* when the 300-token interaction cannot produce a usable model JSON (DeepSeek
  reasoning tokens count toward the cap), returns a local four-point rubric
  result with low confidence and human review instead of an unvalidated model
  answer. It never substitutes a model result that was not received,
* rejects an oversized task (>600 chars), response (>5,000 chars) or speaking
  transcript (>800 chars) with 413 `assessment_input_too_long` instead of
  silently truncating assessment evidence.

Identical task + response + target + rubric version reuse a validated stored
evaluation (`cached: true`) with zero provider tokens. Malformed output stores
nothing. Every `ai_assessments` row records the response hash, prompt version,
schema validity, validity, token counts, latency, calls and feedback. `ai_usage`
also stores assessment id, validity, schema status, interaction id and budget
diagnostics. Learners can only read their own sessions; routes use the
authenticated user id.

## 8. Controlled administrative actions

`POST /api/v1/intelligence/admin/actions` prepares an allowlisted action and
returns a preview plus a one-time confirmation token (10 minutes, SHA-256
stored). `POST .../actions/{id}/confirm` requires the **same administrator**,
the token, the still-valid permission and an unexpired record. Allowed actions:
account suspension, session revocation, subscription change, feature flag
change, configuration publication, maintenance mode. Execution calls the same
admin service functions as the panel, then records `ai.action_execute` in the
audit log. No SQL, shell or arbitrary code is accepted. The copilot itself is
read-only and cannot execute an action.

## 9. Token control: hard 300/300 interaction budget

`server/intelligence/budget.py` owns one `InteractionBudget` per user
interaction. All LLM modes call through it:

* **One model call maximum** per interaction. A second internal call receives
  `call_limit`; it cannot reset the counters or use a fresh budget.
* **Input ceiling 300**: the conservative preflight estimate includes system
  prompt, user message, notes/facts, retrieval, history and chat-template
  overhead. If it exceeds 300, no call is made and the local answer/limitation
  is returned.
* **Output ceiling 300**: `max_tokens` is clamped to the remaining output
  budget and the provider's reported `completion_tokens` is accumulated. A
  provider-reported overspend is withheld and recorded as a violation.
* **No transport retries inside budget**: guarded calls use `retries=0`, so a
  5xx cannot silently become a second billed completion. Repeated user
  interactions need a new interaction id.

ArvanCloud AIaaS exposes usage but **no tokenizer endpoint**; no local
DeepSeek tokenizer is installed. The backend therefore uses a conservative
UTF-8 estimator (bytes/3.8 plus a non-ASCII allowance, template overhead and
an 8% JSON/schema margin) for the preflight, then treats provider
`prompt_tokens`/`completion_tokens` as
authoritative and records the discrepancy. This is not a claim of exact local
tokenization; it is a guard with a margin, and an overshoot is never silently
accepted.

Prompt/context reduction:

* Compact versioned prompts; no verbose mode preambles.
* Learning sends at most two short local records (300 chars total).
* Admin facts/context and developer context are capped before the budget gate.
* No conversation transcript is resent; only the current question and a short
  summary of the existing turn are stored locally.
* Assessment sends one target descriptor, the target scale and four short
  rubric points.
* Local dictionary, grammar rules, objective scoring, routing and placement
  are Python-only. A grammar rule lookup now goes through `grammar.json`
  without a model call.
* ArvanCloud exposes no verified reasoning-effort control, so none is sent.

Diagnostics (`ai_usage`): interaction id, calls, input/output tokens,
estimates, remaining budgets, local hits, fallback reason, provider-reported
usage, discrepancy and budget violation. No prompt text, response text, API key
or password is logged in these rows. Cost stays 0 because no ArvanCloud price
is configured.

Measured on 2026-12-02 on the live endpoint (not a statistical benchmark):

| Interaction | Before | After |
|---|---:|---:|
| Grammar question | local retrieval still called the LLM; prior live equivalent used 1,719 input / 333 output | 0 / 0, route `grammar` |
| Ambiguous learning question | — | 194 input / 197 output, 1 call, no violation |
| Assessment writing sample | prior 596 input / 593 output | 268 input / 300 output, one call; empty content because reasoning consumed the cap, so local rubric fallback with human review |

This is deliberately conservative: some assessment model responses cannot fit
300 output tokens because DeepSeek counts reasoning tokens. The deterministic
level engine remains authoritative, and the local rubric is labelled low
confidence. No answer is silently truncated.

Other controls:

* `ai_usage` also records model, operation, cached tokens, tool calls, latency,
  success and error code.
* Daily token budget (`FLUENTIFY_AI_DAILY_TOKENS`) and per-hour request limits.
* No LLM for arithmetic, expiry, payment status or objective scoring.

## 10. Routes

| Method | Route | Purpose |
|---|---|---|
| POST | `/api/v1/intelligence/learning/chat` | adult learner Q&A |
| POST | `/api/v1/intelligence/admin/chat` | admin read-only copilot |
| POST | `/api/v1/intelligence/developer/chat` | non-production developer mode |
| POST | `/api/v1/intelligence/assessment/evaluate` | learner writing evaluation |
| POST | `/api/v1/intelligence/assessment/sitting` | finished paper: re-marked, evaluated and stored |
| POST | `/api/v1/intelligence/assessment/admin/evaluate` | staff evaluation for an account |
| GET | `/api/v1/intelligence/assessment/blueprint` | approved bank metadata/rubric |
| POST | `/api/v1/intelligence/assessment/sessions` | start adaptive assessment |
| GET | `/api/v1/intelligence/assessment/sessions/{id}` | resume own session |
| POST | `/api/v1/intelligence/assessment/sessions/{id}/answer` | score next item |
| POST | `/api/v1/intelligence/assessment/sessions/{id}/finish` | provisional/confirmed result |
| GET | `/api/v1/intelligence/usage` | token/latency usage |
| GET | `/api/v1/intelligence/admin/reports` | live reports bundle |
| GET | `/api/v1/intelligence/admin/health` | provider/knowledge/prompt health |
| GET | `/api/v1/intelligence/admin/tools` | allowlisted tool catalogue |
| GET | `/api/v1/intelligence/admin/alerts` | open/triaged alerts |
| PATCH | `/api/v1/intelligence/admin/alerts/{id}` | triage an alert |
| POST | `/api/v1/intelligence/admin/detect` | run detection on demand |
| GET/POST | `/api/v1/intelligence/admin/actions` | list / prepare an action |
| POST | `/api/v1/intelligence/admin/actions/{id}/confirm` | execute after confirmation |

All responses are `no-store`; every route requires authentication and
permission, and admin routes reject non-admin sessions.

## 11. Benchmark

`docs/backend/assessment_benchmark.json` is a seven-case **seed** fixture across
Pre-A1–C1, including weak, strong, short and insufficient samples. It is not
human-certified and must not be presented as official CEFR validation.

```bash
python3 tools/benchmark_assessment.py --live --out results.json
python3 tools/benchmark_assessment.py --results results.json
```

The report includes exact agreement, within-one-band agreement, mean absolute
band error, quadratic weighted kappa, per-criterion score MAE, total and average
tokens. `--live` spends provider credit; the default command only describes the
fixture. Replace the seed labels with independent qualified examiner ratings
before making accuracy claims.

## 12. Admin panel

The **Copilot** tab provides: chat with suggested operational questions, a live
report button, security alerts with triage, usage/token cards, and a
prepare→preview→confirm flow for sensitive actions. It shows the timestamp and
source of live data and labels read-only facts separately from interpretation.
The copilot cannot silently change anything.

## 13. Testing and limitations

`tests/test_intelligence.py` and `tests/test_assessment_engine.py` use a fake
transport to verify the adapter's route/header/body, usage accounting,
deterministic routing, objective marking, adaptive session ownership,
assessment validation/capping, invented-evidence rejection, cache reuse,
benchmark metrics, tool permissions, action confirmation, retrieval and prompt
injection handling without spending API credit.

Not verified here: an official CEFR/human-examiner validation (the seed
benchmark is not certified), native tool calling/response_format (disabled),
and embedding-quality parity with a real vector database. The adapter contract
is the documented ArvanCloud one; `ai-check` verifies the configured endpoint
in each deployed environment. A live assessment run is a smoke test, not
statistical evidence of examiner accuracy.

## 14. The study plan (assessment → order)

The Home card's plan has two writers and one authority. The **level check**
decides the level; the deterministic planner
(`server/intelligence/study_plan.py` / `web/study_plan.js`) orders sections
from it and always works offline. The **DeepSeek planner**
(`server/intelligence/study_plan_ai.py`) reorders the *same* evidence and, when
it answers, its order is stored by assessment.

Flow, `POST /api/v1/study-plan`:

```
assessment result (level + per-skill band/share)
  → compact evidence + filtered catalog      (Python, prompt.context_text)
  → DeepSeek, one call, JSON only           (prompts.PLAN)
  → validate                                (identity, version, level,
                                              registry, tier, duplicates, order)
  → store in study_plans (owner, assessment, version, level, plan)
  → web/study_plan.js adopt()               (level + registry checked again)
```

* **The evidence is small by construction.** The model receives the
  assessment id, the evaluation version, the level, the measured skill bands and
  shares, and the ids of the sections this level may be offered. It never sees
  the paper, the answers, the writing task or the knowledge base, and titles are
  resolved from the registry so a section cannot come back renamed.
* **Its level cannot move.** `assessment_id`, `evaluation_version` and
  `cefr_level` must come back exactly as they were sent; anything else is
  rejected, never stored, never shown.
* **Its sections must exist and fit.** Every id must be in the registry, inside
  the level's tier ceiling, appear once, and leave `pathpanel` last when chosen.
  `lvlpanel` and `rpanel` are refused: the paper is not a lesson, and the
  review queue belongs to a provisional plan.
* **One operation, 500 tokens.** `PlanBudget` asks for 120 output tokens,
  refuses a preflight estimate above 360 input tokens, makes at most one call
  with no retries, and rejects the answer if provider-reported input+output
  exceeds 500. Measured live (six profiles, DeepSeek-V4-Flash): 285–294 tokens
  (223–242 in, 60–63 out), 3.9 s average.
* **The model is asked not to think.** DeepSeek-V4-Flash spends its output on a
  chain of thought before content, and AIaaS counts it in `completion_tokens`.
  `thinking: {type: "disabled"}` was verified with a controlled call on
  2026-12-04 (same prompt, 61 completion tokens, valid JSON, ~5 s). It is
  behind `FLUENTIFY_AI_NO_THINKING`.
* **Reuse, not a new plan per render.** A stored plan for exactly this
  (owner, assessment id, evaluation version) is returned without a call; a new
  evaluation writes a new row. The page has the same rule in its own storage: a
  plan belongs to one evaluation (level + `at`), and `ensure()` returns the plan
  saved for that evaluation whoever wrote it, so the local engine never rebuilds
  over a server order. `adopt()` replaces only the record that evaluation
  already owns — a late answer about a superseded check is dropped rather than
  written over a retake, and with no record to replace nothing is written at
  all.
* **Fallback.** No configured provider, no account/install key, a rate limit, a
  budget rejection, a timeout, or an unreadable/invalid answer all return the
  deterministic plan with `source: "deterministic"` and the reason. The learner
  always has a plan; only the model-written one is missing. Kids never receive a
  model-written plan.
* **Identity.** An account owns the plan (`user:<id>`); an install with no
  account uses the page's own quest-sync key (`device:<key>`), the same anonymous
  identity it already syncs progress with. No other personal data is sent.

`tests/test_study_plan_ai.py` covers the budget (including a provider that
reports 600 tokens), every validation refusal, persistence and reuse, the
fallbacks, and a model that reads the evidence so two B1 learners with different
weaknesses get different orders. In the app, a B1 card with Grammar at A1 and
Listening at A2 renders "Grammar · Listening · Vocabulary · Reading strategies ·
Learning path" from DeepSeek, and the same plan is still there after a reload.

## 15. The finished sitting (evidence → evaluation → plan)

`POST /api/v1/intelligence/assessment/sitting` is the step the app was missing:
until it existed, the paper was marked in the page and the only thing the
server ever saw was the result the page had already computed, sent to
`/study-plan` so DeepSeek could order sections. The answers never left the
device. `server/intelligence/assessment_sitting.py` now takes them.

Flow:

```
page finishes the paper
  → POST {k or session, result, answers{}, writing{}}
  → assessment_engine rebuilds the state and re-marks every answer   (Python)
  → level, per-skill bands, confidence, missing evidence              (engine)
  → one DeepSeek read of the same evidence: per-skill weakness/strength
  → reconciliation: the engine's level stands, a model level that differs
    is stored as a disagreement and never applied
  → one row in assessment_evaluations (owner, assessment, version)
  → the plan for that evaluation from study_plan_ai.ensure
  → the page stores the notes with the result and shows them in the report
```

* **The level is Python's, in both directions.** Every answer is validated
  against the approved bank (`item_by_id`, `validate_answer`) and marked by
  `assessment_engine.is_correct`; unknown ids, wrong types and text no writing
  task owns are dropped. A page that reports C1 from A1 answers stores A1, and
  the difference is written to `drift` rather than rejected, so an old build or
  a hand-edited storage entry is visible instead of silent.
* **The model diagnoses, it does not place.** It receives the level, the status,
  the per-skill counts, the three most frequent missed subskills and one writing
  sample (70 characters) — nothing else. Notes naming a skill the paper did not
  measure are dropped, and an answer that volunteers another level is recorded
  as `disagreement: {engine, model, resolution: "engine_kept"}`.
* **Insufficient evidence is a result.** Fewer answers than the A1 block is
  stored as `insufficient` with a null level, no plan and no model call.
* **One call, 300 tokens.** The read uses `InteractionBudget` with
  `thinking: {type: "disabled"}`; the measured payload for a B1 paper with a
  writing sample is 286 estimated tokens. A refusal (unconfigured provider,
  budget, rate limit, unreadable JSON, provider error) leaves the engine's
  evaluation intact, records the reason and stores it.
* **One row per evaluation.** The unique index on (owner, assessment, version)
  makes a resubmission a read: the same level, the same notes, the same plan,
  no new call. The deterministic plan is attached to a stored read without a
  model call, so an offline retry cannot bill for the same paper twice.
* **The plan is the existing one.** `study_plan_ai.ensure` and the 500-token
  `PlanBudget` are unchanged; the evaluation's `assessment_id` is the same id
  the client's `/study-plan` call uses, so both paths land on one row.
* **The page never waits.** `Level.submitSitting()` posts after the report is
  painted, sends its anonymous install key when there is no account, ignores
  every failure, and only shows the notes for the evaluation it produced
  (`saved.at === result.at`).

## 16. Evidence, and what has not been validated

Four tools keep the assessment honest, and none of them is a substitute for
validation. They are run by hand and their outputs are committed.

### 16.1 Two different things on the report

The model's notes were being read as an examiner report. They are not, and the
page no longer suggests they are.

* **AI diagnostic signals** — the one 300-token reply, unchanged. Compact,
  evidence-quoted, labelled as a model's signals about this paper.
* **Assessment evidence report** — rendered in Python from the evidence stored
  with the evaluation (`assessment_sitting._evidence`), in a closed drawer under
  the skill profile: skill, band, task, the learner's own answer (a chosen
  option is shown in words, not as an index), the mark and its detail, plus what
  the paper could not show. No model call is made to render it.

The drawer shows the answers that were actually submitted. If the stored
evaluation has no evidence, the drawer is not rendered at all rather than
rendered empty.

### 16.2 C2 coverage (pilot, not validation)

`docs/backend/c2_suite.json` holds four C2 tasks with a matched C1/C2 response
pair each, reference notes for every response, and `tools/c2_reference.py` to
check the suite and run it through the real writing evaluator.

* Descriptor coverage: seven of the nine abilities the brief names. Complex
  language comprehension is not covered (it needs a C2 reading task, and the
  paper's bank stops at C1); this is declared by `--check`, not hidden.
* The reference labels are editorial, written against the CEFR descriptors by
  the assessment team. They are not independent examiner ratings.
* Results at the app's 300-token budget: 8 replies, none usable — the model
  runs out of tokens mid-object on ~100-word C2 samples. That is a finding
  about the budget, recorded in `docs/backend/c2_results.json`.
* Results at a 700-token diagnostic cap (same prompt, not a product change):
  4/8 exact, 6/8 within one band, 1 pair separated, 1 tied, 2 inverted. The
  evaluator does **not** reliably place a C2 sample above its matched C1
  sample. C2 is therefore not established for any skill, and the live paper
  still stops at C1 by design.

### 16.3 Speaking and listening

`tools/check_audio.py` asserts the media claims against the code and writes
`docs/backend/audio_audit.json`. Ten checks pass.

* Speaking: practice only. No recording, no upload, no pronunciation mark; the
  bank's speaking skill is `assessed: false`, and the level check lists speaking
  as untested. A practice task is not a speaking assessment and no speaking
  level is assigned.
* Listening: scored, but the stimulus is the device's own voice
  (`speechSynthesis`, 18 call sites, 10 items each with a script). Voice, rate
  and accent differ between browser, phone and the Android WebView, so a
  listening score is not reproducible across devices. No recorded audio ships
  in the repository; a controlled audio benchmark does not exist yet.

### 16.4 Calibration

`tools/build_calibration_pilot.py` writes a clearly labelled **synthetic** pilot
(20 simulated learners, 60 items, 1200 responses, fixed seed, checksum).
`tools/calibrate_assessment.py` produces `docs/backend/calibration_report.md`
and `calibration_results.json`: item difficulty and point-biserial
discrimination, the level confusion matrix, agreement, flagged items with a
recommendation and an audit-trail table.

Status, stated plainly: editorial alignment done; expert review partial
(editorial, internal); empirical performance pilot only; statistical
calibration pending; validation pending; monitoring not started. Quadratic
weighted kappa is deliberately not computed (20 paired ratings, threshold 40),
Rasch is not attempted (20 learners cannot separate item difficulty from
ability), and no held-out comparison is reported (10 learners per arm is noise).
No number from the pilot describes a real learner.

### 16.5 Test database isolation

`config.db_path()` resolves `FLUENTIFY_DB` per connection and `db.migrate()`
reads the applied schema version from the database it is given, so there is no
process-wide "already migrated" flag. `tests/dbutil.py` gives each suite its own
file and an explicit owner; `tests/test_db_isolation.py` covers sequential,
concurrent, repeated, interrupted and partial-setup lifecycles, and
`tools/check_isolation.py` runs the suites concurrently and repeatedly against
separate paths.

## 17. The H1 benchmark: live accuracy, and the planner defect it found

`tools/bench_assessment.py` runs the real pipeline — `assessment_sitting.submit`,
the same 300-token sitting call, the same stored evaluation, the same 500-token
planner — over 27 fixtures in `docs/backend/bench_fixtures.json` (three per
level A1–C2, plus profile, borderline, mix and unreliable suites). Each fixture
gets its own temporary database and a `device:bench_*` owner, so no learner's
data is read or written. The reference label lives only in the fixture.

Fixtures are built from the approved bank by arithmetic rather than by opinion:
`earned = objective correct + writing points/4` out of 65, with the engine's own
cutoffs (11 A1, 23 A2, 34 B1, 46 B2, 58 C1). `tools/build_bench_fixtures.py`
refuses to write the file if a fitted fixture misses its target band.

### 17.1 Result (DeepSeek-V4-Flash via ArvanCloud, 2026-12-07)

| Measure | Result |
|---|---|
| Exact level, all 27 | 23/27 (85.2%) |
| Exact level, reachable bands (C2 papers excluded) | 23/24 (95.8%) |
| Within one band | 27/27 (100%) |
| Severe errors (2+ bands) | 0 |
| Valid sitting replies | 25/26 (one invalid JSON, engine level unaffected) |
| Plans generated | 26/26, of which 25 from the model and 1 deterministic fallback |
| Plan ↔ assessment / version / level sync | 26/26 |
| Valid section ids, no duplicates, no excluded sections | 26/26 |
| Plans fit the 500-token operation | max 397 tokens (mean 366) |
| Mean plan quality (4-criterion rubric) | 4.44 / 5 |
| Mean weakness coverage | 0.66 |
| Mean latency per fixture (sitting + plan) | 6.7 s (max 11.5 s) |
| Repeat consistency (a1-v1, b1-v1, c1-v1 twice) | level 6/6 identical, plan 2/3 identical |

Two full runs were made after the planner fix. Both gave 23/27 exact and 27/27
within one band; the plan came from the model for 26/26 in the first and 25/26 in
the second (one `unknown_section` rejection fell back to the deterministic
planner, which is the designed behaviour, not a broken page). The sitting call
returned invalid JSON once in 26, and Python's level and plan were still
produced. The numbers above are the second run; both JSONs are reproducible with
the command at the end of this section.

The only exact-level misses are the three C2 fixtures. That is a known ceiling,
not a model error: the bank stops at C1 and `level_from` caps there, so a C2
fixture is a top-of-C1 paper and both Python and the model answer C1. The
conversion table is `docs/backend/bench_report.md`, regenerated by the runner.

### 17.2 Defect found: the planner was answering with skill names

Before this benchmark the model was asked to "order the given section ids" with
the catalog sent as a bare list (`["gpanel","vpanel",…]`). Across 27 live
sittings the plan call failed validation 20 times: 18 `sections` (a count
outside 3–6, usually 9–10 ids), one `unknown_section` (the model answered
`"grammar"`, a skill name, instead of the section id) and one `no_json`. Only 6
answers were accepted. Every rejection fell back to the deterministic planner,
which is correct but is not the model's plan.

Fix, in the existing pipeline rather than beside it:

* `study_plan_ai.context_text` now sends `n` (the level's plan size) and the
  catalog as `id=skills` pairs, so the mapping the model was guessing at is in
  the prompt in ~40 tokens.
* `prompts.PLAN` states the exact count, says ids end in `panel`, and forbids
  skill words. `PLAN_SCHEMA_VERSION` moved to `2026-12-07.1`, so
  `EVALUATION_VERSION` moved with it and old plans are not reused.
* The 500-token operation and the 120-token answer cap are unchanged; measured
  plan operations now run 340–393 tokens.

After the fix: 25–26 of 26 plans come from the model per run, the rest fall
back, and no plan violates a gate.

Rerun it (each run spends real provider credit and writes a fresh temporary
database):

    python3 tools/bench_assessment.py --suite all          # live, writes the report
    python3 tools/bench_assessment.py --offline --suite all  # plumbing only
    python3 -m unittest tests.test_bench_fixtures            # no provider calls

### 17.3 Limits this benchmark does not remove

C2 is unreachable by construction, so its three fixtures grade the ceiling, not
the level. Weakness coverage of 0.64 is a real observation: the model sometimes
leaves one measured weak skill out of the plan, even though every id it names is
valid. The rubric scores that instead of hiding it. Fixtures are fitted from a
bank that itself awaits statistical calibration (§16), so agreement here is
agreement with the bank's arithmetic, not with a human examiner. A single
provider, a single model and one run per fixture (three repeated) is not a
stability study. `--offline` runs the same harness against a deterministic
double and proves the plumbing only; the report labels it as such.
