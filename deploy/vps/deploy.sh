#!/usr/bin/env bash
# Fluentify -> ArvanCloud VPS, one repeatable command.
#
#   ./deploy/vps/deploy.sh            # ship the working copy as it is
#
# What it does, in order:
#   1. copies the sources to /opt/fluentify (never .git, var/, android/, tests/)
#   2. creates the service account, the data directory and the environment file
#      (the environment file is written once and never overwritten)
#   3. installs and starts the systemd unit
#   4. installs the Nginx site and reloads it
#   5. checks /health/live and /health/ready on the server itself
#
# It never touches the database: the SQLite file lives in /var/lib/fluentify,
# outside the copied tree, and is created or migrated by the app itself.
# No --delete is used, so a file that leaves the repository stays on the server
# until someone removes it by hand. That is deliberate: a wrong exclude must not
# be able to wipe a deployment.
set -euo pipefail

HOST="${FLUENTIFY_SSH:-fluentify-vps}"
APP=/opt/fluentify
VAR=/var/lib/fluentify
ENVFILE=/etc/fluentify/fluentify.env
NAME=server-f7c02664-afc5-4f7e-b749-23d8ca0cc088.ir-thr-fr1.arvancompute.ir
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"

echo "== 1. copy sources to $HOST:$APP"
ssh "$HOST" "mkdir -p $APP"
rsync -az \
  --exclude '.git/' --exclude '.venv/' --exclude 'var/' --exclude 'android/' \
  --exclude 'tests/' --exclude '__pycache__/' --exclude '*.pyc' \
  --exclude 'node_modules/' --exclude 'web/app/src/' --exclude 'web/app/node_modules/' \
  --exclude '.env' --exclude '.env.example' --exclude '.arvan-storage.env' \
  --exclude '.bbc-storage.env' --exclude 'tmp-*.png' \
  "$ROOT/" "$HOST:$APP/"

echo "== 2. account, directories, environment"
# The ArvanCloud AI key travels inside the environment file, over SSH, and is
# never printed. It is read from the local .env, which is git-ignored.
AI_LINES="$(python3 - "$ROOT/.env" <<'PY'
import sys, pathlib
path = pathlib.Path(sys.argv[1])
if not path.exists():
    sys.exit(0)
keep = ("ARVAN_AI_API_KEY", "ARVAN_AI_ENDPOINT", "ARVAN_AI_MODEL")
for raw in path.read_text(encoding="utf-8").splitlines():
    line = raw.strip()
    if line.startswith("#") or "=" not in line:
        continue
    name = line.split("=", 1)[0].strip()
    if name in keep:
        print(line)
PY
)"
printf '%s\n' "$AI_LINES" | ssh "$HOST" "APP=$APP VAR=$VAR ENVFILE=$ENVFILE bash -s" <<'EOS'
set -euo pipefail
id -u fluentify >/dev/null 2>&1 || useradd --system --home "$VAR" --shell /usr/sbin/nologin fluentify
install -d -o fluentify -g fluentify -m 750 "$VAR" "$VAR/content"
install -d -m 755 /var/www/fluentify-acme
install -d -m 750 /etc/fluentify
if [ ! -f "$ENVFILE" ]; then
  secret="$(python3 -c 'import secrets;print(secrets.token_urlsafe(48))')"
  cat > "$ENVFILE" <<EOF
FLUENTIFY_ENV=production
FLUENTIFY_HOST=127.0.0.1
FLUENTIFY_PORT=8765
FLUENTIFY_SECRET=$secret
FLUENTIFY_VAR=$VAR
FLUENTIFY_DB=$VAR/fluentify.sqlite3
FLUENTIFY_CONTENT_DIR=$VAR/content
FLUENTIFY_SITE_URL=https://NAME
FLUENTIFY_ALLOWED_ORIGINS=https://NAME
FLUENTIFY_COOKIE_SECURE=1
FLUENTIFY_COOKIE_SAMESITE=Strict
EOF
  chmod 640 "$ENVFILE"
  chown root:fluentify "$ENVFILE"
  echo "   wrote a new environment file with a fresh FLUENTIFY_SECRET"
else
  echo "   environment file kept as it is"
fi
# AI keys: appended only when the file does not carry them yet.
if ! grep -q '^ARVAN_AI_API_KEY=' "$ENVFILE" && [ -s /dev/stdin ]; then
  cat >> "$ENVFILE"
  echo "   AI keys appended"
fi
chown root:fluentify "$ENVFILE"; chmod 640 "$ENVFILE"
chown -R fluentify:fluentify "$APP"
EOS

echo "== 3. systemd unit"
ssh "$HOST" "APP=$APP ENVFILE=$ENVFILE" bash -s <<'EOS'
set -euo pipefail
install -m 644 "$APP/deploy/systemd/fluentify.service" /etc/systemd/system/fluentify.service
systemctl daemon-reload
systemctl enable fluentify >/dev/null
systemctl restart fluentify
EOS

echo "== 4. nginx site"
sed "s/HOSTNAME/$NAME/g" "$ROOT/deploy/vps/fluentify.nginx.conf" \
  | ssh "$HOST" "cat > /etc/nginx/sites-available/fluentify.conf && \
      ln -sf /etc/nginx/sites-available/fluentify.conf /etc/nginx/sites-enabled/fluentify.conf && \
      rm -f /etc/nginx/sites-enabled/default && nginx -t && systemctl reload nginx"

echo "== 5. health check on the server"
ssh "$HOST" 'set -e
  for i in $(seq 1 20); do
    if curl -fsS -m 3 http://127.0.0.1:8765/health/live >/dev/null 2>&1; then break; fi
    sleep 1
  done
  echo -n "live:  "; curl -sS -m 5 http://127.0.0.1:8765/health/live || true; echo
  echo -n "ready: "; curl -sS -m 10 http://127.0.0.1:8765/health/ready || true; echo
  systemctl is-enabled nginx fluentify'

echo "done. Update the TLS certificate with: ssh $HOST certbot --nginx -d $NAME"
