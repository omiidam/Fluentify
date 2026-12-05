"""The Review panel is TypeScript now, and the page ships that bundle.

The deck's rules are covered by the bun test in web/app/test; this suite covers
the seam around it, which is where a migration of this kind breaks:

    the page has no second Review object to fight the app for the panel
    the built bundle is the one the page inlines, at the marker, in both builds
    nothing outside the app still reaches for the removed internals

Run:  python3 -m unittest tests.test_review_ui -v
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP = ROOT / "web" / "app"
BUNDLE = APP / "adults.js"


def webapp_source() -> str:
    return (ROOT / "webapp.py").read_text(encoding="utf-8")


def bun() -> str | None:
    found = shutil.which("bun")
    if found:
        return found
    import os

    fallback = os.environ.get("FREEBUFF_BUN")
    return fallback if fallback and Path(fallback).exists() else None


class BundleTests(unittest.TestCase):
    def setUp(self) -> None:
        self.src = webapp_source()

    def test_the_built_bundle_exists(self) -> None:
        self.assertTrue(BUNDLE.exists(),
                        "web/app/adults.js is missing - run tools/build_app.py")
        self.assertGreater(BUNDLE.stat().st_size, 50_000,
                           "a bundle this small cannot contain React and the panel")

    def test_the_bundle_really_is_not_the_type_sources_inlined(self) -> None:
        js = BUNDLE.read_text(encoding="utf-8")
        self.assertIn("AdultsUI", js)
        self.assertNotIn("</script", js.lower(),
                         "a literal close tag would end the page's script early")
        self.assertNotIn("import ", js[:400],
                         "the page has no module loader: the bundle must be self-contained")

    def test_the_page_has_no_second_review_object(self) -> None:
        self.assertNotIn("const Review = {", self.src,
                         "two stores for one panel is the fight this removed")
        self.assertNotIn("Review.paintBadge", self.src)

    def test_the_page_inlines_the_bundle_at_its_marker(self) -> None:
        self.assertIn('adults_ui()', self.src)
        self.assertIn('"/*__ADULTS_UI__*/", adults_ui()', self.src)
        self.assertIn("def adults_ui()", self.src)

    def test_the_apk_build_inlines_the_bundle_too(self) -> None:
        apk = (ROOT / "build_apk_ui.py").read_text(encoding="utf-8")
        self.assertIn('"/*__ADULTS_UI__*/"', apk,
                      "an APK without the bundle has a Review panel that never paints")

    def test_opening_the_panel_asks_the_app_to_repaint(self) -> None:
        self.assertIn("rpanel: () => { if (window.AdultsUI) window.AdultsUI.review.open(); }",
                      self.src)

    def test_the_rendered_page_carries_the_app(self) -> None:
        import webapp

        page = webapp.render_page()
        self.assertNotIn("/*__ADULTS_UI__*/", page,
                         "an unsubstituted marker ships a page with no panel")
        self.assertIn("window.AdultsUI", page)
        self.assertIn('id="rbody"', page)
        self.assertNotIn('id="rtop"', page,
                         "the tab bar is built by React now")


class DeckRuleTests(unittest.TestCase):
    """The bun suite, run from the Python side so one command covers both."""

    def test_the_deck_suite_passes(self) -> None:
        runner = bun()
        if not runner:
            self.skipTest("bun is not installed")
        proc = subprocess.run([runner, "test"], cwd=str(APP),
                              capture_output=True, text=True)
        # bun prints its summary to the terminal, not to a pipe, so the exit
        # status is the report; a failure is also echoed for the message.
        self.assertEqual(proc.returncode, 0, proc.stdout[-2000:] + proc.stderr[-2000:])

    def test_the_type_sources_compile_strictly(self) -> None:
        runner = bun()
        if not runner:
            self.skipTest("bun is not installed")
        proc = subprocess.run([runner, "x", "tsc", "--noEmit"], cwd=str(APP),
                              capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stdout[-3000:] + proc.stderr[-3000:])

    def test_no_suppressed_errors_in_the_app(self) -> None:
        for path in (APP / "src").rglob("*.ts*"):
            text = path.read_text(encoding="utf-8")
            for marker in ("@ts-ignore", "@ts-expect-error", "@ts-nocheck", "as any"):
                self.assertNotIn(marker, text, f"{path.relative_to(ROOT)} suppresses a type")


class PackageTests(unittest.TestCase):
    def test_the_app_has_one_dependency_set(self) -> None:
        pkg = json.loads((APP / "package.json").read_text(encoding="utf-8"))
        self.assertEqual(sorted(pkg["dependencies"]), ["react", "react-dom"])
        self.assertIn("typescript", pkg["devDependencies"])

    def test_no_lockfile_drift_for_the_wrong_package_manager(self) -> None:
        self.assertTrue((APP / "bun.lock").exists() or (APP / "bun.lockb").exists(),
                        "the lockfile is the install's source of truth")
        self.assertFalse((APP / "package-lock.json").exists())


if __name__ == "__main__":
    unittest.main()
