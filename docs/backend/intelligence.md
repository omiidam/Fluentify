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

The evaluator receives the task, response, target CEFR level and the approved
rubric from `level_test.json`. It must return a strict JSON object with four
criterion scores (0–5), evidence quotes, errors, strengths, development areas,
confidence and human-review flag. The backend validates and clamps it, computes
a weighted score, maps it to a CEFR band and **caps the result at the target**.
Placement remains the assessment engine's; low confidence forces human review.
Every evaluation is stored in `ai_assessments`.

If the model output is malformed, nothing is stored and the API returns a
retryable `assessment_failed`; objective scoring is unaffected.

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

## 9. Token control

* Stable system prefix per mode (`prompts.py`, hashed versions).
* Compact evidence JSON (≤6,000 chars) + top knowledge (≤8,000 chars).
* Task-specific output caps: 500–1,600 tokens. DeepSeek-V4-Flash counts
  reasoning tokens toward `max_tokens`, so assessment has enough headroom for
  the complete JSON object.
* No whole-repository or whole-database prompts.
* `ai_usage` records model, operation, input/output/cached tokens, tool calls,
  latency, success and error code. Cost is left at 0 because no ArvanCloud
  price is configured — it is not invented.
* Daily token budget (`FLUENTIFY_AI_DAILY_TOKENS`) and per-hour request limits.
* No LLM for arithmetic, expiry, payment status or objective scoring.

## 10. Routes

| Method | Route | Purpose |
|---|---|---|
| POST | `/api/v1/intelligence/learning/chat` | adult learner Q&A |
| POST | `/api/v1/intelligence/admin/chat` | admin read-only copilot |
| POST | `/api/v1/intelligence/developer/chat` | non-production developer mode |
| POST | `/api/v1/intelligence/assessment/evaluate` | learner writing evaluation |
| POST | `/api/v1/intelligence/assessment/admin/evaluate` | staff evaluation for an account |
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

## 11. Admin panel

The **Copilot** tab provides: chat with suggested operational questions, a live
report button, security alerts with triage, usage/token cards, and a
prepare→preview→confirm flow for sensitive actions. It shows the timestamp and
source of live data and labels read-only facts separately from interpretation.
The copilot cannot silently change anything.

## 12. Testing and limitations

`tests/test_intelligence.py` uses a fake transport to verify the adapter's
route/header/body, usage accounting, deterministic routing, tool permissions,
assessment validation/capping, action confirmation, retrieval and prompt
injection handling without spending API credit.

Not verified here: a live ArvanCloud response (no credential), native tool
calling/response_format (disabled), and embedding-quality parity with a real
vector database. The adapter's contract is the one documented by ArvanCloud and
must be re-checked with `ai-check` in each deployed environment.
