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


class ReviewControlTests(unittest.TestCase):
    """The bookmark on every word card, and the four icons in the panel.

    The deck is tested in bun; what is checked here is that the two surfaces
    are wired to it and that neither grew a colour of its own - a verdict
    icon that hardcodes a hex is an icon that breaks in the other theme.
    """

    def setUp(self) -> None:
        self.src = webapp_source()
        self.panel = (APP / "src" / "review" / "ReviewPanel.tsx").read_text(encoding="utf-8")
        self.button = (APP / "src" / "review" / "ReviewButton.ts").read_text(encoding="utf-8")
        self.icons = (APP / "src" / "review" / "icons.ts").read_text(encoding="utf-8")
        self.mount = (APP / "src" / "review" / "mount.tsx").read_text(encoding="utf-8")
        self.reader = (APP / "src" / "vocab" / "Reader.tsx").read_text(encoding="utf-8")

    def test_every_vocabulary_card_carries_the_bookmark(self) -> None:
        # The bookmark is placed by the one component that draws a word card,
        # from the deck's own button builder - never a second control.
        self.assertIn("const node = ports().bookmark?.({ en, fa, level }) ?? null;",
                      self.reader)
        row = self.reader.split("export function WordsPage", 1)[1].split("export function WordPage", 1)[0]
        self.assertIn("<Mark en={pair[0]}", row)
        word = self.reader.split("export function WordPage", 1)[1].split("export function ExamplesPage", 1)[0]
        self.assertIn("<Mark en={pair[0]}", word, "the word page lost its own bookmark")

    def test_the_card_stays_a_button_and_the_bookmark_sits_beside_it(self) -> None:
        row = self.reader.split("export function WordsPage", 1)[1].split("export function WordPage", 1)[0]
        self.assertIn('<div className="vcell"', row)
        self.assertIn('className="vword"', row)
        self.assertNotIn("b.append(mark)", row,
                         "a button inside a button is not markup a browser keeps")

    def test_the_bookmark_is_one_control_over_the_one_deck(self) -> None:
        self.assertIn("deck.toggle(entry)", self.button)
        self.assertIn("deck.has(entry)", self.button)
        self.assertIn("aria-pressed", self.button)
        self.assertIn("REVIEW_CHANGED", self.button)
        self.assertIn("button: (entry: WordEntry) => createReviewButton(deck, entry)",
                      self.mount)

    def test_the_four_answers_are_icons_with_their_meaning_kept(self) -> None:
        answers = re.search(r"const ANSWERS: Answer\[\] = \[(.*?)\];", self.panel, re.S)
        self.assertTrue(answers, "the panel must keep one list of answers")
        body = answers.group(1)
        for verdict, cls, label, fa in ((0, "again", "Again", "دوباره"),
                                        (1, "hard", "Hard", "سخت"),
                                        (2, "good", "Good", "خوب"),
                                        (3, "easy", "Easy", "آسان")):
            with self.subTest(verdict=label):
                self.assertRegex(body, rf"verdict: {verdict},\s*label: '{label}', fa: '{fa}'")
                self.assertIn(f"cls: '{cls}'", body)
        # No button may print the label: the four words are the tooltip now.
        self.assertNotIn(">{a.label}<", self.panel)
        self.assertNotIn("v.label}", self.panel)
        self.assertIn("title={`${a.label} — ${a.fa}`}", self.panel)
        self.assertIn("aria-label={`${a.label} — ${a.fa}`}", self.panel)
        self.assertIn("reviewIcon(a.glyph, 'rvact-i')", self.panel)

    def test_the_verdict_reaches_the_schedule_unflattened(self) -> None:
        self.assertIn("deck.gradeWord(item?.id ?? led.en, verdict)", self.panel)
        self.assertIn("onPick={(verdict) => grade(current, verdict)}", self.panel)

    def test_the_icons_are_drawn_here_not_imported(self) -> None:
        for glyph in ("bookmark", "bookmarkOn", "again", "hard", "good", "easy"):
            with self.subTest(glyph=glyph):
                self.assertRegex(self.icons, rf"\n  {glyph}:\n")
        self.assertIn("currentColor", self.icons)
        self.assertNotIn("from 'lucide", self.icons)

    def test_the_control_colours_come_from_the_theme(self) -> None:
        start = self.src.index("/* ---------- the review control")
        block = self.src[start:start + 6000]
        self.assertNotRegex(block, r"#[0-9a-fA-F]{3,8}",
                            "a verdict icon must not carry a colour of its own")
        for cls, var in (("again", "--rv-again"), ("hard", "--rv-hard"),
                         ("good", "--rv-good"), ("easy", "--rv-easy")):
            with self.subTest(answer=cls):
                self.assertTrue(
                    re.search(rf"\.rvact\.{cls}\s+\{{\s*--rv:\s*var\({re.escape(var)}\)", block),
                    f".rvact.{cls} does not take {var}")
        self.assertIn(".rvb.on", block)
        self.assertIn('@media (prefers-reduced-motion: reduce)', block)
        # The four answers are their own tokens, and both themes define them:
        # a panel that scopes --leaf to its own mood must not merge two answers.
        tokens = dict.fromkeys(("--rv-again", "--rv-hard", "--rv-good", "--rv-easy"))
        for var in tokens:
            self.assertEqual(self.src.count(var + ":"), 2,
                             f"{var} must be defined once per theme")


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
