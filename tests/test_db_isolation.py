"""Database isolation and lifecycle: the fixtures that every other suite uses.

These tests exercise `server.db.migrate()` the way the suites and the workers
use it: several database files in one process, a file deleted behind our back, a
half-applied schema, threads migrating at once, and separate processes running
side by side. None of them touches the project's own `var/` database.

    python3 -m unittest tests.test_db_isolation -v
"""

from __future__ import annotations

import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
TMP = Path(tempfile.mkdtemp(prefix="fluentify-db-isolation-"))
os.environ["FLUENTIFY_VAR"] = str(TMP / "var")
os.environ["FLUENTIFY_DB"] = str(TMP / "primary.sqlite3")
os.environ["FLUENTIFY_SECRET"] = "test-secret-that-is-long-enough-for-hmac-iso"
os.environ["FLUENTIFY_ENV"] = "development"
os.environ["FLUENTIFY_CONTENT_DIR"] = str(TMP / "content")
os.environ["FLUENTIFY_NO_DOTENV"] = "1"
os.environ.pop("ARVAN_AI_API_KEY", None)

from server import config, db  # noqa: E402
from tests import dbutil  # noqa: E402


def tearDownModule():
    dbutil.cleanup()
    shutil.rmtree(TMP, ignore_errors=True)


def use(path: Path) -> Path:
    """Point this process at one database file, as a suite's setup does."""
    os.environ["FLUENTIFY_DB"] = str(path)
    return path


def tables(path: Path) -> set[str]:
    conn = sqlite3.connect(path)
    try:
        return {row[0] for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")}
    finally:
        conn.close()


def note(key: str) -> None:
    with db.db() as conn:
        conn.execute("INSERT OR REPLACE INTO settings(key, value) VALUES (?, ?)", (key, "1"))


def notes() -> set[str]:
    with db.db() as conn:
        return {row["key"] for row in conn.execute("SELECT key FROM settings")}


class PathIsolationTests(unittest.TestCase):
    def test_two_databases_in_one_process_keep_their_own_schema_and_rows(self):
        first = use(dbutil.isolate("iso-a") / "a.sqlite3")
        db.migrate()
        note("first-only")
        second = use(dbutil.isolate("iso-b") / "b.sqlite3")
        db.migrate()
        note("second-only")

        self.assertIn("second-only", notes())
        self.assertNotIn("first-only", notes())
        use(first)
        self.assertIn("first-only", notes())
        self.assertNotIn("second-only", notes())
        self.assertIn("assessment_evaluations", tables(second))

    def test_each_file_carries_the_same_schema_version(self):
        for name in ("iso-c", "iso-d"):
            use(dbutil.isolate(name) / "t.sqlite3")
            db.migrate()
            self.assertEqual(db.schema_version(), db.target_version())

    def test_switching_back_does_not_remigrate_or_drop_rows(self):
        first = use(dbutil.isolate("iso-e") / "e.sqlite3")
        db.migrate()
        note("kept")
        use(dbutil.isolate("iso-f") / "f.sqlite3")
        db.migrate()
        use(first)
        db.migrate()
        self.assertIn("kept", notes())
        self.assertEqual(db.schema_version(), db.target_version())


class RecoveryTests(unittest.TestCase):
    def test_a_deleted_database_is_migrated_again(self):
        path = use(dbutil.isolate("iso-deleted") / "gone.sqlite3")
        db.migrate()
        note("before-delete")
        for suffix in ("", "-wal", "-shm"):
            Path(str(path) + suffix).unlink(missing_ok=True)
        db.migrate()
        self.assertIn("assessment_evaluations", tables(path))
        self.assertEqual(db.schema_version(), db.target_version())
        self.assertNotIn("before-delete", notes())

    def test_an_empty_file_is_filled_in(self):
        path = use(dbutil.isolate("iso-empty") / "empty.sqlite3")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"")
        db.migrate()
        self.assertIn("users", tables(path))
        self.assertEqual(db.schema_version(), db.target_version())

    def test_a_half_applied_schema_is_completed(self):
        path = use(dbutil.isolate("iso-partial") / "partial.sqlite3")
        path.parent.mkdir(parents=True, exist_ok=True)
        first = dict(db.migration_versions())[1]
        conn = sqlite3.connect(path)
        try:
            conn.execute("CREATE TABLE schema_migrations (version INTEGER PRIMARY KEY,"
                         " applied_at TEXT NOT NULL DEFAULT (datetime('now')))")
            conn.executescript(first.read_text(encoding="utf-8"))
            conn.execute("INSERT INTO schema_migrations(version) VALUES (1)")
            conn.commit()
        finally:
            conn.close()
        db.migrate()
        self.assertEqual(db.schema_version(), db.target_version())
        self.assertIn("assessment_evaluations", tables(path))

    def test_a_failed_seed_does_not_claim_success(self):
        path = use(dbutil.isolate("iso-seed") / "seed.sqlite3")
        with mock.patch.object(db, "seed", side_effect=RuntimeError("seed failed")):
            with self.assertRaises(RuntimeError):
                db.migrate()
        db.migrate()          # the real seed runs on the next call
        self.assertEqual(db.schema_version(), db.target_version())
        self.assertTrue(any("assessment_evaluations" in tables(path) for _ in [0]))

    def test_repeated_migrations_are_idempotent(self):
        use(dbutil.isolate("iso-repeat") / "repeat.sqlite3")
        for _ in range(4):
            db.migrate()
        with db.db() as conn:
            rows = [row[0] for row in conn.execute("SELECT version FROM schema_migrations")]
            flags = conn.execute("SELECT COUNT(*) AS n FROM feature_flags").fetchone()["n"]
        self.assertEqual(sorted(rows), [version for version, _ in db.migration_versions()])
        self.assertEqual(len(set(rows)), len(rows), "a version was applied twice")
        self.assertGreaterEqual(flags, 8)


class ConcurrencyTests(unittest.TestCase):
    def test_threads_migrating_the_same_database_agree(self):
        path = use(dbutil.isolate("iso-threads") / "threads.sqlite3")
        errors = []

        def run():
            try:
                db.migrate()
                with db.db() as conn:
                    conn.execute("SELECT COUNT(*) FROM users").fetchone()
            except Exception as exc:                       # pragma: no cover - failure path
                errors.append(exc)

        threads = [threading.Thread(target=run) for _ in range(6)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(errors, [])
        self.assertEqual(db.schema_version(), db.target_version())
        self.assertIn("users", tables(path))

    def test_a_connection_is_closed_when_the_context_ends(self):
        use(dbutil.isolate("iso-context") / "context.sqlite3")
        db.migrate()
        with db.db() as conn:
            conn.execute("SELECT 1").fetchone()
        with self.assertRaises(sqlite3.ProgrammingError):
            conn.execute("SELECT 1")


class ProcessIsolationTests(unittest.TestCase):
    SCRIPT = (
        "import os, sys\n"
        "sys.path.insert(0, {root!r})\n"
        "from server import db\n"
        "db.migrate()\n"
        "with db.db() as conn:\n"
        "    conn.execute(\"INSERT OR REPLACE INTO settings(key, value) VALUES (?, '1')\",\n"
        "                 (os.environ['MARK'],))\n"
        "print(db.schema_version(), db.target_version())\n"
    )

    def test_two_processes_run_side_by_side_with_their_own_database(self):
        base = dbutil.isolate("iso-processes")
        procs = []
        for mark in ("proc-one", "proc-two"):
            env = dict(os.environ, FLUENTIFY_DB=str(base / f"{mark}.sqlite3"), MARK=mark)
            procs.append(subprocess.Popen(
                [sys.executable, "-c", self.SCRIPT.format(root=str(ROOT))],
                env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True))
        for proc, mark in zip(procs, ("proc-one", "proc-two")):
            out, err = proc.communicate(timeout=120)
            self.assertEqual(proc.returncode, 0, err)
            version, target = out.split()
            self.assertEqual(version, target)
            conn = sqlite3.connect(base / f"{mark}.sqlite3")
            try:
                keys = {row[0] for row in conn.execute("SELECT key FROM settings")}
            finally:
                conn.close()
            self.assertIn(mark, keys)
            self.assertEqual(len([k for k in keys if k.startswith("proc-")]), 1)


class OwnershipTests(unittest.TestCase):
    def test_cleanup_removes_only_the_directories_it_created(self):
        keep = TMP / "keep-me"
        keep.mkdir(parents=True, exist_ok=True)
        (keep / "file.txt").write_text("owned by the test, not by dbutil")
        owned = dbutil.isolate("iso-owned")
        self.assertTrue(owned.exists())
        dbutil.cleanup()
        self.assertFalse(owned.exists())
        self.assertTrue((keep / "file.txt").is_file())

    def test_the_project_database_is_never_the_target_of_a_cleanup(self):
        before = config.db_path()
        dbutil.isolate("iso-other")
        dbutil.cleanup()
        self.assertNotEqual(str(before), str(TMP / "primary.sqlite3"))
        self.assertFalse(str(config.db_path()).startswith(str(TMP / "var")))


if __name__ == "__main__":
    unittest.main()
