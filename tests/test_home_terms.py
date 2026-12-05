"""The Home page's bilingual dictionary, held to its own rules.

Home speaks English and explains itself in Persian, and the two must agree
everywhere: one Persian per English term, no term left untranslated, short
equivalents under titles and one line of explanation behind the ? control. The
dictionary also decides how much help a learner gets, from the band their level
check already awarded - never a second assessment.

These checks run the shipped `web/home.terms.js` under node, then read the
page module for the things a dictionary cannot check: that every key it asks
for exists, and that every Persian line it prints carries dir and lang.

    python3 -m unittest tests.test_home_terms -v
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TERMS = ROOT / "web" / "home.terms.js"
HOME = ROOT / "web" / "home.js"
PLAN = ROOT / "web" / "study_plan.js"
PERSIAN = re.compile(r"[\u0600-\u06FF]")


def node_json(expression: str, *paths: str) -> object:
    """Run a node expression with the given files read into `files`."""
    if not shutil.which("node"):
        raise unittest.SkipTest("node is needed to run the shipped dictionary")
    script = (
        "const fs = require('fs');"
        "const files = process.argv.slice(1).map((p) => fs.readFileSync(p, 'utf8'));"
        "const out = (() => {" + expression + "})();"
        "process.stdout.write(JSON.stringify(out));"
    )
    proc = subprocess.run(["node", "-e", script, *paths],
                          capture_output=True, text=True)
    if proc.returncode != 0:
        raise AssertionError(proc.stderr[-2000:] or proc.stdout[-2000:])
    return json.loads(proc.stdout)


TERMS_EXPR = """
const HomeTerms = new Function(files[0] + '; return HomeTerms;')();
return {
  T: HomeTerms.T,
  tiers: ['PRE', 'A1', 'A2', 'B1', 'B2', 'C1', 'C2', '', null, 'B9']
    .map((b) => [String(b), HomeTerms.tierFor(b)]),
  fa: {
    full: {
      today: HomeTerms.faFor('today', 'full'),
      plan: HomeTerms.faFor('plan', 'full'),
      streak: HomeTerms.faFor('streak', 'full'),
    },
    balanced: {
      today: HomeTerms.faFor('today', 'balanced'),
      plan: HomeTerms.faFor('plan', 'balanced'),
    },
    light: {
      today: HomeTerms.faFor('today', 'light'),
      week: HomeTerms.faFor('week', 'light'),
      plan: HomeTerms.faFor('plan', 'light'),
      skills: HomeTerms.faFor('skills', 'light'),
    },
  },
  hints: {
    balancedToday: HomeTerms.hintFor('today', 'balanced'),
    lightToday: HomeTerms.hintFor('today', 'light'),
    lightPlan: HomeTerms.hintFor('plan', 'light'),
    lightSkills: HomeTerms.hintFor('skills', 'light'),
  },
  sections: HomeTerms.SECTION_FA,
  why: HomeTerms.WHY_FA,
};
"""


@unittest.skipUnless(shutil.which("node"), "node is needed to run the shipped dictionary")
class DictionaryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.data = node_json(TERMS_EXPR, str(TERMS))
        cls.terms: dict[str, dict[str, str]] = cls.data["T"]  # type: ignore[assignment]

    def test_the_terms_home_asks_for_all_exist(self) -> None:
        home = HOME.read_text(encoding="utf-8")
        literal = re.findall(
            r"(?:HomeTerms\.get|faFor|hintFor|head)\('([a-zA-Z][\w.]*)'", home)
        asked = set(literal)
        asked |= set(re.findall(r"\['(quick\.[a-z]+)',", home))
        # 'skill.' + id is built at render time, so only its prefix is visible here.
        asked = {k for k in asked if not k.endswith(".")}
        missing = sorted(k for k in asked if k not in self.terms)
        self.assertFalse(missing, "Home asks for terms the dictionary does not hold: "
                         + ", ".join(missing))
        self.assertGreater(len(asked), 15, "Home is expected to use the dictionary")

    def test_the_dictionary_holds_nothing_the_page_does_not_use(self) -> None:
        # An entry nobody reads still looks like a promise; it rots the moment a
        # card is renamed. Skill names are the one family built at render time.
        home = HOME.read_text(encoding="utf-8")
        unused = []
        for key in self.terms:
            # 'skill.' + id is built at render time, so look for the id instead.
            needed = key.split(".", 1)[1] if key.startswith("skill.") else key
            if f"'{needed}'" not in home:
                unused.append(key)
        self.assertFalse(unused, "terms Home no longer reads: " + ", ".join(sorted(unused)))

    def test_every_term_has_a_real_persian_equivalent(self) -> None:
        for key, term in self.terms.items():
            with self.subTest(term=key):
                self.assertTrue(term.get("en"), f"{key} has no English")
                fa = term.get("fa", "")
                self.assertTrue(fa, f"{key} has no Persian")
                self.assertNotEqual(fa.strip(), term["en"].strip(),
                                    f"{key} is not translated")
                self.assertRegex(fa, PERSIAN, f"{key}'s Persian has no Persian letters")

    def test_one_persian_for_each_english(self) -> None:
        seen: dict[str, tuple[str, str]] = {}
        for key, term in self.terms.items():
            en = term["en"].strip().lower()
            if en in seen and seen[en][1] != term["fa"]:
                self.fail(f"'{term['en']}' is translated two ways: "
                          f"{seen[en][1]} ({seen[en][0]}) and {term['fa']} ({key})")
            seen.setdefault(en, (key, term["fa"]))

    def test_titles_stay_short_and_hints_stay_one_line(self) -> None:
        # A card name is an equivalent, not a definition; a hint is one line shown
        # under a card head, so it may explain but must not unfold into a page.
        labels = [k for k in self.terms if "." not in k]
        labels += [k for k in ("plan.title", "plan.start", "plan.resume",
                               "plan.take", "plan.provisional") if k in self.terms]
        for key in labels:
            with self.subTest(label=key):
                self.assertLessEqual(len(self.terms[key]["fa"]), 34,
                                     f"{key}'s Persian is a sentence, not a label")
        for key, term in self.terms.items():
            with self.subTest(hint=key):
                hint = term.get("hint", "")
                self.assertLessEqual(len(hint), 110, f"{key}'s hint is a paragraph")
                self.assertNotIn("\n", hint, f"{key}'s hint is not one line")
                self.assertLessEqual(hint.count("."), 2,
                                     f"{key}'s hint runs to several sentences")

    # ---- the tiers -------------------------------------------------------
    def test_the_band_decides_the_amount_of_help(self) -> None:
        tiers = dict(self.data["tiers"])  # type: ignore[arg-type]
        for band in ("PRE", "A1", "A2"):
            self.assertEqual(tiers[band], "full", band)
        for band in ("B1", "B2"):
            self.assertEqual(tiers[band], "balanced", band)
        for band in ("C1", "C2"):
            self.assertEqual(tiers[band], "light", band)

    def test_no_assessment_is_balanced_not_beginner(self) -> None:
        tiers = dict(self.data["tiers"])  # type: ignore[arg-type]
        for band in ("", "null", "B9"):
            self.assertEqual(tiers[band], "balanced", f"band {band!r}")

    def test_light_hides_familiar_terms_and_keeps_the_opaque_ones(self) -> None:
        fa = self.data["fa"]  # type: ignore[index]
        self.assertEqual(fa["light"]["today"], "")
        self.assertEqual(fa["light"]["week"], "")
        self.assertTrue(fa["light"]["plan"], "a study plan still needs its name")
        self.assertTrue(fa["light"]["skills"], "a skill map still needs its name")
        self.assertEqual(fa["full"]["today"], fa["balanced"]["today"],
                         "the equivalent does not change with the tier, only its presence")

    def test_explanations_follow_the_same_rule(self) -> None:
        hints = self.data["hints"]  # type: ignore[index]
        self.assertTrue(hints["balancedToday"])
        self.assertEqual(hints["lightToday"], "")
        self.assertTrue(hints["lightPlan"])
        self.assertTrue(hints["lightSkills"])
        self.assertRegex(hints["lightSkills"], PERSIAN)

    # ---- coverage ---------------------------------------------------------
    def test_every_plan_section_has_a_persian_name(self) -> None:
        plan = PLAN.read_text(encoding="utf-8")
        ids = set(re.findall(r"\{id: '([a-z]+)', title:", plan))
        self.assertGreaterEqual(len(ids), 10)
        sections = self.data["sections"]  # type: ignore[index]
        missing = sorted(i for i in ids if i not in sections)
        self.assertFalse(missing, "a plan section with no Persian: " + ", ".join(missing))

    def test_every_recommendation_has_a_persian_reason(self) -> None:
        home = HOME.read_text(encoding="utf-8")
        skills = set(re.findall(r"skill: '([a-z ]+)'", home))
        self.assertGreaterEqual(len(skills), 6)
        why = self.data["why"]  # type: ignore[index]
        missing = sorted(s for s in skills if s not in why)
        self.assertFalse(missing, "a recommendation with no Persian reason: "
                         + ", ".join(missing))
        for skill, text in why.items():
            self.assertRegex(text, PERSIAN, f"{skill} has no Persian")


class PageTests(unittest.TestCase):
    """What the dictionary cannot see: how the page prints it."""

    def setUp(self) -> None:
        self.home = HOME.read_text(encoding="utf-8")

    def test_every_persian_line_carries_its_direction_and_language(self) -> None:
        # faLine() is the only place a Persian element is written, so no card can
        # print Persian without dir and lang by accident.
        self.assertEqual(self.home.count('class="hfa'), 1,
                         "Persian must go through faLine(), which sets dir and lang")
        for tag in re.findall(r'<[a-z]+ class="hplan-fa"[^>]*>', self.home):
            self.assertIn('dir="rtl"', tag, "the plan's Persian title needs dir")
            self.assertIn('lang="fa"', tag, "the plan's Persian title needs lang")
        helper = re.search(r"function faLine\(text, cls, tag\) \{(.*?)\n  \}", self.home, re.S)
        self.assertTrue(helper, "faLine() is the one way the page prints Persian")
        body = helper.group(1)
        self.assertIn('dir="rtl"', body)
        self.assertIn('lang="fa"', body)

    def test_the_tier_is_set_on_both_renders(self) -> None:
        self.assertEqual(self.home.count("setTier(level.overall)"), 2,
                         "the dashboard and the plan must use the same tier")
        self.assertIn("tier = HomeTerms.tierFor(band)", self.home)

    def test_home_really_is_bilingual_in_both_directions(self) -> None:
        # English must survive: the page is an English app with help, not a
        # translated one. Every card title still comes from `en`.
        for key in ("today", "week", "skills", "review", "continue", "mission",
                    "milestones"):
            self.assertTrue(f"head('{key}'" in self.home,
                            f"{key} lost its dictionary heading")
        self.assertTrue("'Micro-mission'" not in self.home,
                        "the glossary's Daily mission is the one name")

    def test_the_help_control_is_a_real_control(self) -> None:
        self.assertIn("data-help-panel", self.home)
        self.assertIn("aria-expanded", self.home)
        self.assertIn("closeHelp(root)", self.home)
        self.assertIn("ev.key !== 'Escape'", self.home,
                      "a popover that Escape cannot close is a trap")

    def test_light_tier_still_prints_the_section_names_in_english(self) -> None:
        self.assertTrue("HomeTerms.get(key).en" in self.home,
                        "quick actions must read their English from the dictionary")

    def test_the_page_carries_the_dictionary_in_both_builds(self) -> None:
        webapp = (ROOT / "webapp.py").read_text(encoding="utf-8")
        apk = (ROOT / "build_apk_ui.py").read_text(encoding="utf-8")
        self.assertIn('"/*__HOME_TERMS_JS__*/", home_asset("home.terms.js")', webapp)
        self.assertIn('"/*__HOME_TERMS_JS__*/"', apk)
        # It must be inlined before the module that reads it.
        self.assertLess(webapp.index("/*__HOME_TERMS_JS__*/"), webapp.index("/*__HOME_JS__*/"))


if __name__ == "__main__":
    unittest.main()
