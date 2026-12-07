"""One temporary database per suite, owned by the suite that asked for it.

The suites in this repository can run in one process (`unittest discover`), in
separate processes, or side by side in CI. A single module-level database path
made those modes fight: whichever suite imported `server.config` first decided
where every later suite wrote, and a suite that cleaned up its temporary
directory could delete a database another suite still needed.

`isolate()` gives the calling suite a fresh file and points the process at it;
`cleanup()` removes only the directories this helper created. Nothing here
touches the project's own `var/` database.
"""

from __future__ import annotations

import os
import shutil
import tempfile
from pathlib import Path

_OWNED: list[Path] = []


def isolate(name: str) -> Path:
    """Point this process at a new database file and return its directory."""
    base = Path(tempfile.mkdtemp(prefix=f"fluentify-{name}-"))
    os.environ["FLUENTIFY_DB"] = str(base / "test.sqlite3")
    _OWNED.append(base)
    return base


def cleanup() -> None:
    """Delete the directories this helper created, and nothing else."""
    while _OWNED:
        shutil.rmtree(_OWNED.pop(), ignore_errors=True)


def owned() -> list[Path]:
    return list(_OWNED)
