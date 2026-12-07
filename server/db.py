"""SQLite access, versioned migrations and seed data.

One connection per request keeps the stdlib HTTP server thread-safe without a
pool; SQLite's WAL mode lets the admin panel read while a learner syncs.
"""

from __future__ import annotations

import json
import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path

from . import config

_LOCK = threading.Lock()
MIGRATIONS = Path(__file__).resolve().parent / "migrations"


def connect() -> sqlite3.Connection:
    path = config.db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, timeout=10, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA busy_timeout = 5000")
    return conn


@contextmanager
def db():
    conn = connect()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def migration_versions() -> list[tuple[int, Path]]:
    """Every migration on disk, in order, as (version, file)."""
    found = []
    for path in sorted(MIGRATIONS.glob("*.sql")):
        try:
            found.append((int(path.name.split("_", 1)[0]), path))
        except ValueError:
            continue
    return found


def target_version() -> int:
    return max((version for version, _ in migration_versions()), default=0)


def applied_version(conn: sqlite3.Connection) -> int:
    """What this particular database has, read from the database itself."""
    row = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='schema_migrations'"
    ).fetchone()
    if not row:
        return 0
    latest = conn.execute("SELECT COALESCE(MAX(version), 0) AS v FROM schema_migrations").fetchone()
    return int(latest["v"] or 0)


def schema_version() -> int:
    """The migration level of the database this process is pointed at."""
    with db() as conn:
        return applied_version(conn)


def migrate() -> None:
    """Bring *this* database file up to date.

    There is no process-wide "already migrated" flag: the answer lives in the
    database, so a suite that points FLUENTIFY_DB at its own file gets its own
    schema, a file deleted by someone else is rebuilt on the next call, and two
    workers cannot believe the other one's migration happened. Idempotent, and
    cheap enough to call at every start-up and test class.
    """
    target = target_version()
    with _LOCK:
        path = config.db_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        with db() as conn:
            conn.execute(
                "CREATE TABLE IF NOT EXISTS schema_migrations ("
                "version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL DEFAULT (datetime('now')))")
            applied = {row[0] for row in conn.execute("SELECT version FROM schema_migrations")}
            for version, migration in migration_versions():
                if version in applied:
                    continue
                conn.executescript(migration.read_text(encoding="utf-8"))
                conn.execute("INSERT OR IGNORE INTO schema_migrations(version) VALUES (?)",
                             (version,))
            if applied_version(conn) < target:
                raise RuntimeError("migrations did not reach the target schema version")
        # Seed is idempotent and is what a half-finished first run needs.
        seed()


DEFAULT_CONFIG = {
    "schema_version": 1,
    "maintenance": {
        "enabled": False,
        "message_en": "",
        "message_fa": "",
        "starts_at": None,
        "ends_at": None,
        "platforms": ["web", "android"],
    },
    "application": {
        "minimum_version": "1.0.0",
        "latest_version": "1.0.0",
        "update_policy": "optional",
        "store_url": "",
        "notes_en": "",
        "notes_fa": "",
    },
    "content": {"manifest_version": 0},
    "ux": {"announcements": True, "show_sync_status": True},
}

DEFAULT_FLAGS = [
    ("chatbot", "Conversational tutor", 1, '["web","android"]', None, '["adult","kids"]'),
    ("vocabulary", "Vocabulary panels", 1, '["web","android"]', None, '["adult","kids"]'),
    ("listening", "Listening and BBC catalog", 1, '["web","android"]', None, '["adult","kids"]'),
    ("reading", "Reading and stories", 1, '["web","android"]', None, '["adult","kids"]'),
    ("assessments", "Level check and exams", 1, '["web","android"]', None, '["adult","kids"]'),
    ("kids_games", "Kids games and Hero Quest", 1, '["web","android"]', None, '["kids"]'),
    ("sync", "Progress synchronisation", 1, '["web","android"]', None, '["adult","kids"]'),
    ("subscriptions", "Paid entitlement surfaces", 0, '["web","android"]', None, '["adult"]'),
]


def seed() -> None:
    """Insert the first published configuration and the known flags.

    Only when absent, so restarting the service never overwrites what an
    administrator published.
    """
    with db() as conn:
        active = conn.execute("SELECT value FROM settings WHERE key='active_config_version'").fetchone()
        if not active:
            conn.execute(
                "INSERT INTO config_versions(id, version, document, status, published_at) "
                "VALUES (?, 1, ?, 'published', strftime('%Y-%m-%dT%H:%M:%fZ','now'))",
                ("cfg-1", json.dumps(DEFAULT_CONFIG, ensure_ascii=False)))
            conn.execute("INSERT INTO settings(key, value) VALUES ('active_config_version','1')")
        for key, description, enabled, platforms, min_version, audiences in DEFAULT_FLAGS:
            conn.execute(
                "INSERT OR IGNORE INTO feature_flags"
                "(key, description, enabled, platforms, min_version, audiences) "
                "VALUES (?,?,?,?,?,?)",
                (key, description, enabled, platforms, min_version, audiences))


def get_setting(key: str, default: str | None = None) -> str | None:
    with db() as conn:
        row = conn.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return row["value"] if row else default


def set_setting(key: str, value: str) -> None:
    with db() as conn:
        conn.execute(
            "INSERT INTO settings(key, value, updated_at) VALUES (?,?,strftime('%Y-%m-%dT%H:%M:%fZ','now')) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at",
            (key, value))


def audit(conn: sqlite3.Connection, actor_id: str | None, actor_email: str | None,
          action: str, target: str = "", meta: dict | None = None,
          ip: str = "") -> None:
    conn.execute(
        "INSERT INTO audit_logs(actor_id, actor_email, action, target, meta, ip) "
        "VALUES (?,?,?,?,?,?)",
        (actor_id, actor_email, action, target[:200],
         json.dumps(meta or {}, ensure_ascii=False)[:4000], ip[:64]))
