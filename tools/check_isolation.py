#!/usr/bin/env python3
"""Run the database-backed suites side by side and twice over.

`unittest discover` proves the suites share one process safely. This proves the
other two arrangements the project actually ships in: several suites at once in
separate processes (CI matrix, parallel runners), and the same suite repeated.

Each child gets its own FLUENTIFY_DB and its own temporary directory, so a
failure here is a real isolation failure rather than a shared-file accident.

    python3 tools/check_isolation.py
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SUITES = (
    "tests.test_server",
    "tests.test_auth_isolation",
    "tests.test_intelligence",
    "tests.test_study_plan_ai",
    "tests.test_assessment_sitting",
    "tests.test_db_isolation",
)


def run(suite: str, base: Path, label: str) -> tuple[bool, str]:
    env = dict(os.environ,
               FLUENTIFY_DB=str(base / f"{label}.sqlite3"),
               FLUENTIFY_VAR=str(base / "var"),
               FLUENTIFY_CONTENT_DIR=str(base / "content"),
               FLUENTIFY_SECRET="test-secret-that-is-long-enough-for-parallel-run",
               FLUENTIFY_ENV="development",
               FLUENTIFY_NO_DOTENV="1")
    env.pop("ARVAN_AI_API_KEY", None)
    proc = subprocess.run([sys.executable, "-m", "unittest", suite],
                          cwd=ROOT, env=env, capture_output=True, text=True, timeout=900)
    tail = (proc.stderr or proc.stdout).strip().splitlines()[-1:] or [""]
    return proc.returncode == 0, tail[0]


def main() -> int:
    failures = 0

    with tempfile.TemporaryDirectory(prefix="fluentify-parallel-") as tmp:
        base = Path(tmp)
        procs = []
        for index, suite in enumerate(SUITES):
            env = dict(os.environ,
                       FLUENTIFY_DB=str(base / f"par-{index}.sqlite3"),
                       FLUENTIFY_VAR=str(base / f"var-{index}"),
                       FLUENTIFY_CONTENT_DIR=str(base / f"content-{index}"),
                       FLUENTIFY_SECRET="test-secret-that-is-long-enough-for-parallel-run",
                       FLUENTIFY_ENV="development", FLUENTIFY_NO_DOTENV="1")
            env.pop("ARVAN_AI_API_KEY", None)
            procs.append((suite, subprocess.Popen(
                [sys.executable, "-m", "unittest", suite], cwd=ROOT, env=env,
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)))
        for suite, proc in procs:
            out, err = proc.communicate(timeout=900)
            ok = proc.returncode == 0
            failures += 0 if ok else 1
            print(f"{'PASS' if ok else 'FAIL'}  concurrently  {suite}"
                  f"{'' if ok else '  ' + (err or out).strip().splitlines()[-1]}")

    for round_number in (1, 2):
        with tempfile.TemporaryDirectory(prefix="fluentify-repeat-") as tmp:
            base = Path(tmp)
            for suite in SUITES:
                ok, tail = run(suite, base, f"r{round_number}")
                failures += 0 if ok else 1
                print(f"{'PASS' if ok else 'FAIL'}  run {round_number}      {suite}"
                      f"{'' if ok else '  ' + tail}")

    loaded = unittest.defaultTestLoader.loadTestsFromName("tests.test_db_isolation")
    print(f"{'PASS' if loaded.countTestCases() else 'FAIL'}  isolation suite present"
          f"  ({loaded.countTestCases()} tests)")
    if failures:
        print(f"\n{failures} suite run(s) failed")
        return 1
    print("\ndatabase isolation holds: concurrent, sequential and repeated")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
