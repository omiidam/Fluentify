# Fluentify on cPanel

This directory is the cPanel deployment kit. It exists because of one architectural
fact that decides the whole deployment:

> **`webapp.py` is a stdlib `ThreadingHTTPServer`, not a WSGI or ASGI app.**
> cPanel's "Setup Python App" runs applications through **Phusion Passenger**, and
> Passenger owns the listening socket. A process that creates its own socket
> cannot be started there.

`passenger_wsgi.py` bridges the two: it runs the *same* `Handler` in-process and
translates WSGI environ → the handler's request → WSGI response. No route is
reimplemented, no framework is introduced, and `webapp.py` is untouched.

```
internet
   │  https
   ▼
Apache + AutoSSL  (cPanel, document root = the app root)
   │  Passenger / WSGI
   ▼
passenger_wsgi.py ──► webapp.Handler ──► server.api (…/api/v1, /health/*)
                                   └──► the generated page + JSON banks
   │
   ▼
SQLite authority in FLUENTIFY_VAR (outside public_html)
```

## What has to be true on the host

None of this can be checked from this repository - it is a property of the
hosting account. Confirm each item before uploading anything:

| Requirement | Why | Where |
|---|---|---|
| **Setup Python App** (Passenger) | the only supported Python runtime | cPanel → Software |
| Python **3.9+** | f-strings, `dict` typing, `datetime.UTC` use | cPanel → Setup Python App |
| **Terminal/SSH** *or* file upload | to upload the code and run the CLI | cPanel → Advanced |
| **AutoSSL / TLS** | the API refuses production traffic that is not HTTPS | cPanel → SSL/TLS Status |
| **Cron jobs** | `deploy/backup.sh` for the SQLite authority | cPanel → Cron Jobs |
| Writable directory **outside** `public_html` | the database, the signing key, uploaded content | e.g. `~/fluentify-data/` |
| Outbound HTTPS | ArvanCloud/DeepSeek calls come from this process | usually allowed; verify |

There are **no third-party Python packages**. The application is standard
library only, so `pip install` has nothing to fetch and no compiler is needed -
which is what makes it viable on a shared account at all.

## 1. Create the application

cPanel → **Setup Python App** → *Create application*:

- **Python version**: 3.9 or newer
- **Application root**: `fluentify_backend` (a directory in your home, **not**
  inside `public_html`)
- **Application URL**: the domain or subdomain the app is served on
- **Application startup file**: `passenger_wsgi.py`
- **Application Entry point**: `application`

cPanel writes the Passenger block into the document root's `.htaccess` itself.
Do not hand-write `PassengerAppRoot` or `PassengerBaseURI`; they are regenerated.

## 2. Upload the code

Upload the repository into the **application root** (not the document root), so
the layout is:

```
/home/ACCOUNT/fluentify_backend/
    webapp.py  chatbot.py  server/  web/  fonts/  brand/  nlp/  …
    passenger_wsgi.py          ← copy from deploy/cpanel/
    .htaccess                  ← copy from deploy/cpanel/ (document root)
    tmp/                       ← Passenger restart file
```

Upload **only** the application sources. Never upload `.env`, `var/`,
`android/`, `.git/`, `tests/`, screenshots or any `*.sqlite3` file into the
document root.

Copy `deploy/cpanel/passenger_wsgi.py` into the application root, and
`deploy/cpanel/.htaccess` into the directory the domain serves (the document
root). If the application root **is** the document root, both live together.

## 3. Environment

cPanel → Setup Python App → *Environment variables* (or the app's own env file).
Copy `fluentify.env.example` from this directory and fill it in. The three that
must be right:

```ini
FLUENTIFY_ENV=production
FLUENTIFY_SECRET=<48+ random characters>        # python3 -c "import secrets;print(secrets.token_urlsafe(48))"
FLUENTIFY_VAR=/home/ACCOUNT/fluentify-data      # outside public_html
```

`FLUENTIFY_SECRET` is required in production: without it the process refuses to
start rather than signing tokens with a generated key that vanishes on restart.
The database, the content directory and the key all live under `FLUENTIFY_VAR`.

Keep `FLUENTIFY_API_BASE` **empty**: frontend and API share an origin, so the
page calls `/api/v1` on the address it was loaded from. Setting it to a
different origin is only for a split `app.` / `api.` arrangement, and then
`FLUENTIFY_ALLOWED_ORIGINS` must name that origin exactly (never `*`).

Secrets live here, not in the repository - `.env.example` at the project root
documents every variable.

## 4. Restart and verify

Passenger restarts an application when `tmp/restart.txt` is touched:

```bash
mkdir -p /home/ACCOUNT/fluentify_backend/tmp
touch /home/ACCOUNT/fluentify_backend/tmp/restart.txt
```

Then verify the actual public origin - not localhost:

```bash
curl -sS https://APP_DOMAIN/health/live            # {"status": "ok"}
curl -sS https://APP_DOMAIN/health/ready           # {"status":"ready","database":"ok",…}
curl -sS -o /dev/null -w '%{http_code}\n' https://APP_DOMAIN/                 # 200
curl -sS -o /dev/null -w '%{http_code}\n' https://APP_DOMAIN/api/v1/me        # 401
curl -sSI https://APP_DOMAIN/ | grep -i strict-transport                      # HSTS present
curl -sS http://APP_DOMAIN/health/live -o /dev/null -w '%{http_code}\n'       # 301 (redirect to https)
```

`/health/live` proves the process is up; `/health/ready` proves it reached its
database. A 200 page with a 503 on `/health/ready` is a database or permissions
problem, not a routing one.

If the page loads but every API call returns `https_required`, the proxy is not
reporting the scheme. The bridge sets `X-Forwarded-Proto` from the WSGI
`url_scheme` when the header is absent, so this means TLS is genuinely not on
for that request - fix AutoSSL rather than relaxing the check.

## 5. Database and backups

The SQLite authority is created and migrated on first request. It lives at
`$FLUENTIFY_VAR/fluentify.sqlite3`, outside `public_html`, and the Apache rules
in `.htaccess` deny any `*.sqlite3` that reaches the document root by mistake.

Back it up with the repository script (uses SQLite's online backup API and
verifies `integrity_check`):

```bash
FLUENTIFY_DB=/home/ACCOUNT/fluentify-data/fluentify.sqlite3 \
BACKUP_DIR=/home/ACCOUNT/fluentify-backups \
  bash /home/ACCOUNT/fluentify_backend/deploy/backup.sh
```

Add it to **Cron Jobs** daily, and keep the output directory outside the
document root.

**Migrating an existing installation**: stop the old service, copy
`fluentify.sqlite3` (while no process holds it), place it at the new
`FLUENTIFY_DB`, and let the first request run any pending migrations. Keep the
original file intact until the new one has been verified - `server/db.py` records
applied versions in `schema_migrations`, so it will not re-run a migration.

## 6. Administrator

There is no seeded admin account. Create the first one from the application
root, then unset the two variables:

```bash
cd /home/ACCOUNT/fluentify_backend
FLUENTIFY_ADMIN_EMAIL=you@example.com \
FLUENTIFY_ADMIN_PASSWORD='a-long-password' \
  python3 -m server.cli create-admin
```

Production requires MFA enrolment before an administrator can sign in
(`FLUENTIFY_ADMIN_MFA_REQUIRED=1`).

## 7. Application origin for the Android build

Set the same origin at APK build time so the WebView opens the hosted app:

```bash
cd android
gradle -Pfluentify.appUrl=https://APP_DOMAIN assembleDebug
```

`fluentify.appUrl` must be `https://`; the build fails otherwise. Leave it empty
to keep the bundled offline page. An install already on a device only changes
behaviour with a **new APK** - it cannot be switched remotely.

## Limits worth knowing before cutover

- **Passenger request time**: the DeepSeek assessment and study-plan calls can
  take up to `FLUENTIFY_AI_TIMEOUT` (45 s default). Passenger's own request
  timeout must be at least that, or a slow plan dies as a 500. On a shared plan
  the ceiling is the host's; measure it rather than assuming.
- **Concurrency**: Passenger runs a bounded number of processes/threads. The
  app opens one SQLite connection per request, so this is cheap, but a plan with
  two workers serving many learners is not the same as the threaded desktop
  server.
- **No WebSockets / SSE**: the app uses none. Everything is request/response.
- **CPU/memory caps**: streaming a 1.5 MB generated page is cheap (it gzips to
  ~400 KB), but a shared plan may throttle long AI calls.
- **`FFI`/native builds**: none needed - standard library only.

## Verified locally vs. what still needs the host

Verified in this repository (`python3 -m unittest tests.test_cpanel_wsgi`):

- the page, `/health/live`, `/health/ready`, a JSON 404, a CORS preflight and a
  foreign-origin refusal all answer correctly through the WSGI callable;
- a POST body survives environ → `rfile` (register → 201);
- the issued bearer token authorises the next request (`/api/v1/me` → 200);
- a signed-out API call is a 401 JSON envelope, not the page;
- production refuses plain HTTP and accepts `X-Forwarded-Proto: https`;
- the app's own gzip survives the bridge (no double encoding), and transport
  headers are not forwarded;
- the same callable serves over a real socket (`wsgiref`).

Not verified here, and impossible to verify without the account: AutoSSL, the
Passenger process actually starting, `pip`/venv creation, real outbound calls to
ArvanCloud, the public URL, and the physical-device APK.
