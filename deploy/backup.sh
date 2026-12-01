#!/usr/bin/env bash
# Consistent SQLite backup for the Fluentify authority.
#
# Usage:  FLUENTIFY_DB=/var/lib/fluentify/fluentify.sqlite3 \
#         BACKUP_DIR=/var/backups/fluentify deploy/backup.sh
#
# `.backup` uses SQLite's online backup API, so it is safe while the service is
# running (WAL included). The result is checked with integrity_check before it
# is kept. Retain 14 days by default.
set -euo pipefail

DB="${FLUENTIFY_DB:-var/fluentify.sqlite3}"
DIR="${BACKUP_DIR:-var/backups}"
KEEP_DAYS="${KEEP_DAYS:-14}"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
TARGET="$DIR/fluentify-$STAMP.sqlite3"

mkdir -p "$DIR"
python3 - "$DB" "$TARGET" <<'PY'
import sqlite3, sys
source, target = sys.argv[1], sys.argv[2]
src = sqlite3.connect(source)
dst = sqlite3.connect(target)
with dst:
    src.backup(dst)
check = dst.execute("PRAGMA integrity_check").fetchone()[0]
dst.close(); src.close()
if check != "ok":
    raise SystemExit(f"backup integrity check failed: {check}")
print(target)
PY

chmod 600 "$TARGET"
find "$DIR" -name 'fluentify-*.sqlite3' -type f -mtime +"$KEEP_DAYS" -delete
echo "backup written: $TARGET"
