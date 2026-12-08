# Fluentify central service

This document is the audit, design and operations record for the online layer
added beside the existing app. It describes what is actually in the repository,
not an intended future system.

## 1. Current-state audit

| Layer | What existed | What was added |
|---|---|---|
| Web client | One server-rendered page in `webapp.py` (vanilla JS/HTML, not React), responsive web app, local account in `localStorage` with PBKDF2-SHA256, 7-day sliding session, no server identity | `web/cloud/cloud.js` inlined into the page: central API client, online auth, bootstrap, flags, announcements, update check, sync outbox, verified content cache |
| Server | Python stdlib `ThreadingHTTPServer`; `/api/*` read JSON content from disk; `/api/quest/sync` unioned anonymous mission events into `quest_sync/*.json` | `server/` package mounted into the same handler at `/api/v1`, `/health/*`, `/admin`; SQLite authority; no framework or microservices |
| Android | Kotlin `MainActivity` + WebView over `WebViewAssetLoader`; offline bundle in `assets/www`; TTS/STT/Print JS bridges; pinned signing key; cleartext disabled | Keystore-backed `SecureStore.kt` and the `AndroidSecure` bridge (refresh token only); API address injected at build time; navigation still restricted to the asset origin |
| Data | Content JSON at the repository root, mirrored into the APK bundle; per-device learning state in `localStorage` | SQLite tables for accounts, sessions, admin roles, config versions, flags, announcements, releases, content packages, sync records/events and audit logs; local progress data is unchanged |
| Identity | Device-local only, one account per browser | Server registration/login/refresh/revocation/reset, server-side status, sessions and devices; the local hash is used once to migrate an existing account, never stored by the server |
| Kids | Separate `kids` experience selected by age on the device | Audience stored server-side (`adult`/`kids`); flags and content are audience-targeted; admin views redact kids' email for non-superadmins |

The public marketing site (`website/`, `Fluentify website/`) is untouched and
keeps building independently. The Android bundle still contains all learning
content, so the APK remains a complete offline app.

### Architecture

```
                       HTTPS
  Android WebView ───────────────┐
  (assets + cloud.js)            │
                                 ▼
  Web page / admin panel ──► Python ThreadingHTTPServer (webapp.py)
                                 │
                     ┌───────────┴────────────┐
                     │ server/api.py router   │
                     │ auth  appdata  sync    │
                     │ admin  content  audit  │
                     └───────────┬────────────┘
                                 │
                     SQLite (WAL) + content files
```

One process, one database file, modular services. No message broker or
separate identity service is introduced.

## 2. Running it

```bash
python3 -m server.cli init
FLUENTIFY_ADMIN_PASSWORD='…' python3 -m server.cli create-admin --email you@example.com
python3 -m server.cli mfa --email you@example.com   # production requires this
python3 webapp.py                                    # http://127.0.0.1:8765
```

The development signing key and database are created under `var/` (ignored by
git). Production must set `FLUENTIFY_SECRET` and point `FLUENTIFY_VAR` at a
persistent directory; see `.env.example`.

Admin panel: `https://<host>/admin`. Health: `/health/live`, `/health/ready`.

APK with the cloud enabled:

```bash
FLUENTIFY_API_BASE=https://fluentify.example python3 build_apk_ui.py
cd android && ./gradlew assembleDebug
```

Without `FLUENTIFY_API_BASE` the bundle's cloud layer is disabled and the app
behaves as the previous offline build.

## 3. Authentication

* Passwords: Argon2id (m=19 MiB, t=2, p=1) when `argon2-cffi` is
  installed, otherwise stdlib scrypt (N=2^16, r=8, p=1 — 64 MiB per hash,
  benchmarked at ~185 ms). Per-password 16-byte salt; the scheme and its
  parameters are stored in the hash, so an older hash still verifies and is
  upgraded on the next successful sign-in. SHA-256 is used only for random
  refresh/reset token digests, never for a password. Policy enforced on the
  server (8–128 chars, upper/lower, letter+digit, one of `@#$%!`,
  common-password blocklist, no username/name inside).
* Duplicate accounts: `users.username` and `users.email` are `UNIQUE COLLATE
  NOCASE`; the pre-check is a courtesy and the index is the guarantee, so a
  lost race answers 409 `account_exists` instead of half-registering.
* Access token: HMAC-SHA256 signed, 15 minutes, bound to a server session row;
  the server checks the session on every authenticated request.
* Refresh token: 48 random bytes, only its SHA-256 stored; rotated on every
  refresh. Web: HttpOnly, SameSite cookie (Secure in production). Android:
  body token written through the Keystore bridge; access token stays in memory.
* Logout revokes the session; logout-all revokes every session for the user.
  Suspension/disable revokes sessions immediately.
* Rate limits: 10 failed logins per identifier/IP per 15 minutes, 5 reset
  requests, 20 registrations, 10 password-change and 20 verification attempts;
  failed attempts are committed before the error is raised, so the counter is
  not rolled back with the failing request.
* Password change keeps the device that made it signed in (its refresh token
  is rotated) and revokes every other session. `python3 -m unittest
  tests.test_auth_security tests.test_server` covers hashing, uniqueness races,
  sessions, recovery tokens, enumeration and audit contents.
* Offline: the client keeps the last authenticated profile and local data.
  It records `verifiedAt` only when a server call succeeds and stops treating
  the session as open after `FLUENTIFY_OFFLINE_GRACE_DAYS` (default 14), or
  after the 7-day local sliding window.
* Existing device accounts: proven with the local hash on their next sign-in,
  then registered on the server with the same username/password; progress and
  settings are untouched. No plaintext password is migrated or logged.
* Email verification/reset delivery: tokens are created and validated, but this
  deployment has no mail provider. Development returns the reset token so the
  flow is testable; production refuses until a delivery path is configured or
  an operator issues the reset. This is the one intentionally unimplemented
  external dependency, not a silent gap.

## 4. Remote configuration

`GET /api/v1/app/bootstrap` returns one document: config version, account
summary, subscription, maintenance, application versions, content version,
effective feature flags, announcements, UX switches and the offline grace days.

Only this shape is accepted by `PUT /api/v1/admin/app/config` (unknown keys and
wrong types are rejected; max lengths apply; `store_url` must be https):

```json
{
  "schema_version": 1,
  "maintenance": {"enabled": false, "message_en": "", "message_fa": "",
                   "starts_at": null, "ends_at": null, "platforms": ["web","android"]},
  "application": {"minimum_version": "1.0.0", "latest_version": "1.0.0",
                   "update_policy": "optional", "store_url": "",
                   "notes_en": "", "notes_fa": ""},
  "content": {"manifest_version": 0},
  "ux": {"announcements": true, "show_sync_status": true}
}
```

Every publication creates a new immutable version with author, timestamp and
notes. The active pointer can be moved back to any prior version
(`POST /api/v1/admin/app/config/rollback`). Nothing in a configuration can
carry HTML, JavaScript, shell commands or executable code.

## 5. Feature flags

Flags are stored with key, description, enabled, platforms, audiences, minimum
version, rollout percentage, `subscription_required`, status and a
monotonically increasing version. Effective flags are computed **on the
server** for the authenticated account's audience (kids/adults), platform and
version. A kids-only flag is never true for an adult and vice versa. Rollouts
use a stable hash of flag + user id. A flag marked `subscription_required` is
false unless the stored subscription has a paid plan and an active/trialing
status; the client cannot influence that decision. Administrators can toggle
it from the Features table ("Restrict to paid") or via
`PUT /api/v1/admin/features/{key}`.

Seeded flags: `chatbot`, `vocabulary`, `listening`, `reading`, `assessments`,
`kids_games`, `sync`, `subscriptions` (off by default). Toolbar buttons carry
`data-cloud-feature`, and the client hides them when the server says false.
Hiding is presentation only: every server operation still authorises on its
own.

## 6. Releases and updates

`releases` records platform, channel (development/beta/stable), version name
and code, minimum supported version, policy (optional/recommended/required),
notes, download URL, size and SHA-256. `GET /api/v1/app/updates/check` compares
the installed version; bootstrap merges the latest published release over the
configuration's version block. The client shows a banner, never blocks offline
content, and a required update only limits online features.

Android distribution is direct APK (pinned signing key, no Play listing found
in the repository), so no Play Core integration is used. The release record
carries download URL and checksum; installation remains Android's own
user-confirmed package installer. `android/app/build.gradle.kts` bumps the
version code automatically.

## 7. Content packages

`POST /api/v1/admin/content/packages` snapshots an allow-list of verified
content JSON files, copies them under `var/content/<package>/`, records each
SHA-256 and the package hash, version and audience. Endpoints:

* `GET /api/v1/content/manifest` – published packages and file hashes;
* `GET /api/v1/content/packages/{id}` – metadata;
* `GET /api/v1/content/packages/{id}/files/{name}` – one file.

The client downloads missing files, verifies SHA-256 before writing anything,
stores them in IndexedDB, and only then advances its content version. The
previous package is kept. `loadJSON` prefers a verified cached file and falls
back to the bundled/server copy, so an interrupted update cannot break the app.
Only JSON content can be published; no executable files are accepted.

## 8. Synchronisation

Local writes to `fluentify.*` keys are marked in an outbox (localStorage).
A debounced push sends records with client timestamps; the server resolves each
record independently (last write wins per record, tombstones supported) and
increments a per-user revision. A pull returns records after the cursor and
recent append-only events. Events carry their own ids and are inserted with
`INSERT OR IGNORE`, so retries never duplicate progress. Requests are bounded;
pending changes survive failures and relaunches.

The existing anonymous `/api/quest/sync` endpoint is preserved for the kids
game's device-local copy.

## 9. Admin roles

| Role | Read | Account changes | Sessions | Config/flags | Releases | Content | Audit |
|---|---|---|---|---|---|---|---|
| superadmin | all | yes (+ delete, subscription) | yes | write | write | write | yes |
| operations | dashboard, users, audit | no | no | write | read | read | yes |
| support | dashboard, users | status | yes | no | no | no | yes |
| content | dashboard, content, audit | no | no | no | no | write | yes |
| release | dashboard, releases, content, audit | no | no | no | write | read | yes |
| analyst | dashboard, users, audit | no | no | no | no | no | yes |

Every admin route calls `require(permission)` on the server; the panel's hidden
buttons are only a convenience. Admin login is rate-limited, MFA-enforced in
production, and audited. High-risk operations revoke sessions where relevant.
The panel can enrol a TOTP secret (or an operator can with `server.cli mfa`).

## 10. Deployment, backup and recovery

* `deploy/nginx/fluentify.conf` – TLS termination, HSTS, proxy to loopback.
* `deploy/systemd/fluentify.service` – restart policy, `ProtectSystem=strict`,
  writes limited to `FLUENTIFY_VAR`.
* `deploy/backup.sh` – SQLite online backup, integrity check, 14-day retention.
  Restore: stop the service, copy the chosen backup over
  `FLUENTIFY_DB`, keep the WAL/SHM files removed, start the service, then call
  `/health/ready` and sign in.
* Logs: stdout/systemd journal; no passwords, tokens or full personal records
  are written. Audit rows live in the database.
* Monitoring: poll `/health/live` and `/health/ready`; the admin dashboard shows
  genuine counts only (no fabricated active users).

## 10.1 Intelligence layer (AI)

`docs/backend/intelligence.md` documents the verified ArvanCloud AIaaS
contract, configuration, three operating modes, retrieval, allowlisted tools,
controlled actions, CEFR evaluation, security detection, token accounting and
fallback behaviour. The provider key lives only in the backend environment;
the browser and APK call authenticated `/api/v1/intelligence/*` routes.
Put the ArvanCloud key in the project-root `.env` (git-ignored) after
`ARVAN_AI_API_KEY=`, or export it from the service manager; a real exported
variable wins over `.env`. The blank placeholder is in `.env.example`.
Operators run `python3 -m server.cli ai-check` and `ai-index`; the admin panel
has a read-only **Copilot** tab with live reports, alerts, usage and a
prepare → preview → confirm flow for sensitive actions. Streaming is disabled
because ArvanCloud's documented AIaaS contract is non-streaming; see
`docs/backend/intelligence.md` before enabling anything else.

## 11. Verification performed

* `python3 -m unittest tests.test_server tests.test_intelligence` – 30 tests.
* `tests/test_intelligence.py` (16): verified ArvanCloud route/header/body via a
  fake transport, key redaction, dictionary routing with no model call, prompt
  injection flags, learner/admin tool isolation,   deterministic admin facts when
  the provider is unavailable, one-time action confirmation and permission
  rechecks, assessment schema validation and target-level capping, malformed
  output rejection, daily budget enforcement, missing-key refusal, timeout
  handling, transient retry, and `.env` loading that cannot override real
  environment variables. No API credit is spent.
* `tests/test_server.py` – 14 backend tests: hashing/tokens,
  registration, duplicate and weak-password rejection, login/refresh rotation/
  revocation, kids audience, suspension blocks login and refresh, role denial,
  config schema and rollback, audience-targeted flags, bootstrap, idempotent
  per-account sync, release policy, content hashes and the draft→review→
  approved→published→retired workflow, admin MFA code enforcement, no
  plaintext passwords.
* Live HTTP smoke tests: registration, cookie refresh, bootstrap, admin login,
  dashboard, flag update, config publication, content package workflow, sync
  push/pull, suspension 403, `/admin` 200, `/health/ready`.
* Browser end-to-end (fresh incognito storage): the sign-in gate appeared, a
  new account registered against `/api/v1/auth/register`, the stored account
  held no salt/hash, the session was marked `server: true`, the outbox synced
  and emptied, a published content package downloaded, verified and served
  from IndexedDB, and the update banner rendered. The admin panel was signed
  into and the overview, accounts and feature-flag table rendered live data.
* Existing suites after the integration: `check_auth`, `check_ui` (457),
  `check_spell`, `check_quest`, `check_kotlin` (24 checks), `build_apk_ui.py`
  (`node --check`); `tools/check_all.py` except its BBC network check, which
  cannot reach the internet from this machine.
* Android: `./gradlew :app:assembleDebug --offline` produced
  `app-debug.apk`; the Kotlin sources compile against the local SDK.
* Live intelligence smoke (provider configured): `python3 -m server.cli
  ai-check` returned `ok: true` from `DeepSeek-V4-Flash` over
  `https://api.arvancloudai.ir/v1/chat/completions`; a learner grammar question
  returned `route:llm, ai:true`; an admin Copilot question returned
  `ai:true` with live facts; the assessment evaluator returned a validated
  B1 evaluation. The learner dictionary route still answers without a model
  call and `/admin` serves the Copilot tab.
* Not verified: installing and running the APK on a physical device, real
  email delivery, and multi-device behaviour with two devices. The WebView's
  cross-origin cookie path is bypassed by the Keystore refresh-token bridge,
  but it has not been exercised on a device.

## 12. Known limitations / follow-ups

* **Email delivery** for verification and password reset is not configured;
  production returns no token, and an operator must deliver it. Wire an email
  provider and remove `FLUENTIFY_EXPOSE_RESET_TOKEN` from any environment.
* **Background sync** runs while the page is open (on sign-in, reconnect and
  visibility change) and via the debounced outbox. A WorkManager job was not
  added: the learning state lives in WebView local storage, which a native
  worker cannot safely read, and adding the dependency without a data bridge
  would be a job that refreshes nothing.
* **Admin MFA recovery codes** are not implemented; recovery is an operator
  command (`reset-admin-password`) with filesystem access.
* Content packages cover JSON learning data, not images/audio binaries. Media
  remains bundled, which keeps the existing offline guarantees.
* The public marketing website is unchanged and still has its own local demo
  account area; merging it with this identity service is a separate change.
* **AI provider** was not called live: no `ARVAN_AI_API_KEY` is present here.
  The adapter matches ArvanCloud's published AIaaS contract and must be checked
  with `python3 -m server.cli ai-check` in the deployed environment. Native
  provider tool calling and `response_format` remain disabled because AIaaS
  documentation does not promise them; tools are executed server-side.
* **Vector search** uses SQLite FTS5 + a deterministic hashed-token vector, not
  pgvector. This is intentional for the current SQLite deployment; replacing it
  is an infrastructure change, not a behaviour change.
* AI payment analysis is limited to the `payments` ledger written by verified
  provider webhooks; no payment provider is configured in this repository.
