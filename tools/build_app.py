#!/usr/bin/env python3
"""Bundle the Adults TypeScript app into the one file the page inlines.

The app is authored in web/app/src and shipped as web/app/adults.js:

    bun build src/main.tsx --outfile adults.js --target=browser

React, the store and the components end up in that one file, because the page
and the APK both inline their JavaScript: there is no module server, no
import map and no network for a chunk. The build is committed for the same
reason web/boot/boot.js is - neither the browser nor the Gradle build has a
TypeScript compiler, and neither should grow one.

Run this after editing anything in web/app/src/.

    python3 tools/build_app.py
"""

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIR = ROOT / "web" / "app"
SRC = DIR / "src" / "main.tsx"
OUT = DIR / "adults.js"
BUNDLE = ROOT / "tools" / ".cache" / "adults"

# The page inlines this file into a <script> block, so a literal </script> in
# any string - a component's help text, say - would end the block early and
# leave the document broken with no error until the browser parses it.
CLOSE_TAG = re.compile(r"</(script)", re.I)


def bun() -> str:
    """The bun on PATH, or the one the desktop app ships."""
    found = shutil.which("bun")
    if found:
        return found
    fallback = os.environ.get("FREEBUFF_BUN")
    if fallback and Path(fallback).exists():
        return fallback
    sys.exit("build_app: bun is not installed - it is the bundler and the TypeScript compiler here")


def compile_app(bun_bin: str) -> None:
    proc = subprocess.run(
        [bun_bin, "build", str(SRC),
         "--outfile", str(OUT),
         "--target=browser",
         "--format=iife",
         "--minify",
         "--define", 'process.env.NODE_ENV="production"'],
        cwd=str(DIR), capture_output=True, text=True)
    if proc.returncode != 0:
        sys.exit("build_app: the TypeScript did not compile\n" +
                 (proc.stderr or proc.stdout).strip()[:2000])

    js = OUT.read_text(encoding="utf-8")
    # bun stamps the path it read as a leading comment; it is this machine's,
    # so dropping it keeps the committed file identical everywhere.
    js = re.sub(r"\A//[^\n]*\.tsx?\n", "", js).lstrip("\n")
    if "AdultsUI" not in js:
        sys.exit("build_app: the output does not install AdultsUI - check the entry point")
    js = CLOSE_TAG.sub(r"<\\/\1", js)
    OUT.write_text(js, encoding="utf-8")


def check_budget() -> None:
    """Report the payload this adds to a page that is already inlined whole."""
    size = OUT.stat().st_size
    report = BUNDLE.with_suffix(".json")
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(json.dumps({"adults.js": size}), encoding="utf-8")
    print(f"built {OUT.relative_to(ROOT)} ({size / 1024:.1f} KB)")


def main() -> int:
    if not SRC.exists():
        sys.exit(f"build_app: {SRC.relative_to(ROOT)} is missing")
    bun_bin = bun()
    compile_app(bun_bin)
    check_budget()

    if shutil.which("node"):
        check = subprocess.run(["node", "--check", str(OUT)],
                               capture_output=True, text=True)
        if check.returncode != 0:
            sys.exit("build_app: the bundle is not valid JavaScript\n" +
                     (check.stderr or "").strip()[:800])
        print("bundle parses clean (node --check)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
