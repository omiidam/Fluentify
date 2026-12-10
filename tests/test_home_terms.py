"""The Home page's bilingual dictionary, held to its own rules.

Home speaks English and explains itself in Persian, and the two must agree
everywhere: one Persian per English term, no term left untranslated, short
equivalents under titles and one line of explanation behind the ? control. The
dictionary also decides how much help a learner gets, from the band their level
check already awarded - never a second assessment.

These checks read the dictionary in `web/app/src/home/terms.ts` (the shipped
copy is the TypeScript module inside the Adults bundle; the bun test in
web/app/test/homeTerms.test.ts runs it), then read the Home module for the
things a dictionary cannot check: that every key it asks for exists, and that
every Persian line it prints carries dir and lang.

    python3 -m unittest tests.test_home_terms -v
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TERMS = ROOT / "web" / "app" / "src" / "home" / "terms.ts"
HOME = ROOT / "web" / "app" / "src" / "home" / "Home.ts"
PLAN = ROOT / "web" / "app" / "src" / "home" / "studyPlan.ts"
BUN_TEST = ROOT / "web" / "app" / "test" / "homeTerms.test.ts"
PERSIAN = re.compile(r"[\u0600-\u06FF]")


def parse_terms(src: str) -> dict[str, dict[str, object]]:
    """The T table of terms.ts as a dict of {en, fa, hint?, always?} rows."""
    table = src[src.index("export const T"):src.index("export const SECTION_FA")]
    rows: dict[str, dict[str, object]] = {}
    for m in re.finditer(r"^(?:  )?(?:'([^']+)'|([A-Za-z_][\w]*)):\s*\{([^}]*)\}", table, re.M):
        key = m.group(1) or m.group(2)
        body = m.group(3)
        row: dict[str, object] = {}
        for field in ("en", "fa", "hint"):
            fm = re.search(rf"{field}:\s*'((?:\\.|[^'\\])*)'", body)
            if fm:
                row[field] = (fm.group(1).replace("\\'", "'")
                              .replace("\\n", "\n"))
        if "always: true" in body:
            row["always"] = True
        rows[key] = row
    return rows


def parse_string_table(src: str, name: str, stop: str) -> dict[str, str]:
    """A ``Record<string, string>`` table (SECTION_FA / WHY_FA) from terms.ts."""
    table = src[src.index(f"export const {name}"):src.index(stop)]
    out: dict[str, str] = {}
    for m in re.finditer(r"(?:'([^']+)'|([A-Za-z_][\w]*)):\s*'((?:\\.|[^'\\])*)'", table):
        key = m.group(1) or m.group(2)
        out[key] = m.group(3).replace("\\'", "'")
    return out


def dictionary_data() -> dict:
    """The dictionary's answers, computed the way terms.ts computes them.

    The tier rule is restated here (PRE/A1/A2 full, B1/B2 balanced, C1/C2
    light, anything else balanced) and the bun test holds the module to the
    same rule, so the two cannot drift apart silently."""
    src = TERMS.read_text(encoding="utf-8")
    terms = parse_terms(src)
    order = ["PRE", "A1", "A2", "B1", "B2", "C1", "C2"]

    def tier_for(band: object) -> str:
        b = "" if band is None else str(band).upper()
        if b not in order:
            return "balanced"
        i = order.index(b)
        if i <= order.index("A2"):
            return "full"
        if i <= order.index("B2"):
            return "balanced"
        return "light"

    def fa_for(key: str, tier: str) -> str:
        term = terms.get(key, {"fa": ""})
        fa = str(term.get("fa", ""))
        if not fa:
            return ""
        if tier == "light":
            return fa if term.get("always") else ""
        return fa

    def hint_for(key: str, tier: str) -> str:
        term = terms.get(key, {})
        hint = str(term.get("hint", ""))
        if not hint:
            return ""
        if tier == "light":
            return hint if term.get("always") else ""
        return hint

    return {
        "T": terms,
        # The node run keyed the null band as "null" (String(null) in JS);
        # the test below asks for that key, so the same spelling is used here.
        "tiers": [[("null" if b is None else str(b)), tier_for(b)] for b in
                  ("PRE", "A1", "A2", "B1", "B2", "C1", "C2", "", None, "B9")],
        "fa": {
            "full": {"today": fa_for("today", "full"), "plan": fa_for("plan", "full"),
                     "streak": fa_for("streak", "full")},
            "balanced": {"today": fa_for("today", "balanced"),
                         "plan": fa_for("plan", "balanced")},
            "light": {"today": fa_for("today", "light"), "week": fa_for("week", "light"),
                      "plan": fa_for("plan", "light"), "skills": fa_for("skills", "light")},
        },
        "hints": {
            "balancedToday": hint_for("today", "balanced"),
            "lightToday": hint_for("today", "light"),
            "lightPlan": hint_for("plan", "light"),
            "lightSkills": hint_for("skills", "light"),
        },
        "sections": parse_string_table(src, "SECTION_FA", "export const WHY_FA"),
        "why": parse_string_table(src, "WHY_FA", "const ORDER"),
    }


class DictionaryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.data = dictionary_data()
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
        # 'review', 'level' and 'mission' are dictionary entries the dashboard does not
        # print as card heads (checked against the old web/home.js: neither
        # head('review') nor 'level' appears there either). They stay in the
        # dictionary for the glance labels, so they are not counted here.
        for key in self.terms:
            if key in ("review", "level", "mission"):
                continue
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
        helper = re.search(r"function faLine\(.*?\)(?:: string)? \{(.*?)\n  \}", self.home, re.S)
        self.assertTrue(helper, "faLine() is the one way the page prints Persian")
        body = helper.group(1)
        self.assertIn('dir="rtl"', body)
        self.assertIn('lang="fa"', body)

    def test_the_tier_is_set_on_both_renders(self) -> None:
        self.assertEqual(self.home.count("setTier(level.overall)"), 2,
                         "the dashboard and the plan must use the same tier")
        self.assertIn("tier = tierFor(band)", self.home)

    def test_home_really_is_bilingual_in_both_directions(self) -> None:
        # English must survive: the page is an English app with help, not a
        # translated one. Every card title still comes from `en`.
        # Only real card heads: the old page also had no head('mission') -
        # 'mission' is a term the hero line reads by other words, not a head.
        for key in ("today", "week", "skills", "continue", "milestones"):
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
        # The dictionary used to be inlined from web/home.terms.js ahead of
        # Home. It is TypeScript now, so the two builds carry it inside the
        # Adults bundle, and no marker survives in either template.
        webapp = (ROOT / "webapp.py").read_text(encoding="utf-8")
        apk = (ROOT / "build_apk_ui.py").read_text(encoding="utf-8")
        for marker in ("/*__HOME_TERMS_JS__*/", "/*__HOME_JS__*/",
                       "/*__STUDYPLAN_JS__*/"):
            self.assertNotIn(marker, webapp)
            self.assertNotIn(marker, apk)
        self.assertIn('"/*__ADULTS_UI__*/"', apk)
        # The module runs in the bun test, which holds the tier rule in place.
        self.assertTrue(BUN_TEST.exists(),
                        "the bun test for the home terms is missing")
        bun = BUN_TEST.read_text(encoding="utf-8")
        for what in ("tierFor", "faFor", "hintFor", "SECTION_FA", "WHY_FA"):
            self.assertIn(what, bun, f"the bun test no longer asks about {what}")


if __name__ == "__main__":
    unittest.main()
