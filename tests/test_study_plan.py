"""The study plan: one deterministic plan per learner, in Python and in JS.

The page ships `web/study_plan.js`; the server has `study_plan.py`. They must
agree line for line, because the plan a learner is shown cannot depend on which
of the two answered - and the offline APK only ever has the JS one.

    python3 -m unittest tests.test_study_plan
"""

from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from server.intelligence import study_plan

ROOT = Path(__file__).resolve().parent.parent


def profile(overall, **skills):
    """An assessment result in the shape the level check writes."""
    rows = {}
    for name, (band, share) in skills.items():
        rows[name] = {"band": band, "share": share, "asked": 12}
    return {"at": "2026-11-12T09:30:00.000Z", "overall": overall, "skills": rows}


PROFILES = {
    # every skill under the first band: the smallest plan the app can offer
    "pre": profile("PRE", grammar=("PRE", 22), vocabulary=("PRE", 30),
                   reading=("PRE", 18), listening=("PRE", 25)),
    # a beginner whose ear is the weak part
    "a1-listening": profile("A1", grammar=("A1", 71), vocabulary=("A1", 66),
                            reading=("A1", 74), listening=("PRE", 21)),
    # an A2 learner whose words are behind the rest
    "a2-vocab": profile("A2", grammar=("A2", 68), vocabulary=("A1", 33),
                        reading=("A2", 72), listening=("A2", 61)),
    # B1 with grammar as the hole
    "b1-grammar": profile("B1", grammar=("A1", 44), vocabulary=("B1", 70),
                          reading=("B1", 76), listening=("A2", 55),
                          writing=("B1", 63)),
    # B2 reading the long text, so Books is in play
    "b2-reading": profile("B2", grammar=("B2", 74), vocabulary=("B1", 62),
                          reading=("A2", 39), listening=("B2", 69),
                          writing=("B2", 71)),
    # C1, nothing clearly behind: the plan is breadth, not repair
    "c1-solid": profile("C1", grammar=("C1", 82), vocabulary=("C1", 78),
                        reading=("B2", 66), listening=("C1", 80),
                        writing=("C1", 75)),
}


class EngineTests(unittest.TestCase):
    def test_no_assessment_means_no_plan(self):
        self.assertIsNone(study_plan.build(None))
        self.assertIsNone(study_plan.build({}))
        self.assertIsNone(study_plan.build({"overall": None, "skills": {}}))
        self.assertIsNone(study_plan.build({"overall": "not a level"}))

    def test_every_plan_ends_with_the_course(self):
        for name, result in PROFILES.items():
            plan = study_plan.build(result)
            self.assertEqual(plan["sections"][-1]["id"], "pathpanel", name)

    def test_plan_size_follows_the_level(self):
        sizes = {name: len(study_plan.build(result)["sections"])
                 for name, result in PROFILES.items()}
        self.assertEqual(sizes["pre"], 3)
        self.assertEqual(sizes["a1-listening"], 3)
        self.assertEqual(sizes["a2-vocab"], 4)
        self.assertEqual(sizes["b1-grammar"], 5)
        self.assertGreaterEqual(sizes["c1-solid"], 5)

    def test_only_sections_that_exist_are_offered(self):
        known = {s["id"] for s in study_plan.SECTIONS}
        for result in PROFILES.values():
            for section in study_plan.build(result)["sections"]:
                self.assertIn(section["id"], known)

    def test_the_weakest_skill_comes_first(self):
        plan = study_plan.build(PROFILES["a1-listening"])
        self.assertEqual(plan["sections"][0]["id"], "lpanel")
        plan = study_plan.build(PROFILES["a2-vocab"])
        self.assertEqual(plan["sections"][0]["id"], "vpanel")
        plan = study_plan.build(PROFILES["b2-reading"])
        self.assertEqual(plan["sections"][0]["id"], "rdpanel")

    def test_different_holes_at_one_level_give_different_plans(self):
        a = study_plan.build(PROFILES["b1-grammar"])
        b = study_plan.build(PROFILES["b2-reading"])
        self.assertNotEqual([s["id"] for s in a["sections"]],
                            [s["id"] for s in b["sections"]])

    def test_books_only_open_for_a_strong_reader(self):
        for name in ("pre", "a1-listening", "a2-vocab", "b1-grammar"):
            ids = [s["id"] for s in study_plan.build(PROFILES[name])["sections"]]
            self.assertNotIn("bpanel", ids, name)
        high = study_plan.build(PROFILES["c1-solid"])
        self.assertIn("bpanel", [s["id"] for s in high["sections"]])

    def test_unassessed_skills_are_not_scored(self):
        result = profile("A2", grammar=("A2", 70), vocabulary=("B1", 60))
        result["skills"]["listening"] = {"band": None, "share": 0, "asked": 4}
        plan = study_plan.build(result)
        ids = [s["id"] for s in plan["sections"]]
        # nothing measured backs Sounds beyond listening, and listening has no
        # band, so only the measured sections and the course are offered
        self.assertNotIn("phpanel", ids)
        self.assertIn("gpanel", ids)

    def test_an_identical_retake_keeps_the_saved_plan(self):
        result = PROFILES["b1-grammar"]
        plan, wrote = study_plan.prepare(result, existing=None, user="ali")
        self.assertTrue(wrote)
        plan["created"] = "2026-11-12T10:00:00Z"
        again, wrote = study_plan.prepare(result, existing=plan, user="ali")
        self.assertFalse(wrote)
        self.assertEqual(again["created"], "2026-11-12T10:00:00Z")

    def test_a_retake_that_moves_a_skill_rewrites_the_plan(self):
        plan, _ = study_plan.prepare(PROFILES["b1-grammar"], user="ali")
        moved = profile("B1", grammar=("B1", 80), vocabulary=("A1", 30),
                        reading=("B1", 76), listening=("B1", 70))
        plan2, wrote = study_plan.prepare(moved, existing=plan, user="ali")
        self.assertTrue(wrote)
        self.assertEqual(plan2["sections"][0]["id"], "vpanel")

    def test_another_user_does_not_inherit_a_plan(self):
        plan, _ = study_plan.prepare(PROFILES["a2-vocab"], user="ali")
        _, wrote = study_plan.prepare(PROFILES["a2-vocab"], existing=plan, user="sara")
        self.assertTrue(wrote)

    def test_a_stored_plan_is_checked_against_the_registry(self):
        good = study_plan.build(PROFILES["a2-vocab"])
        raw = dict(good)
        raw["sections"] = [{"id": "gpanel", "title": "Wrong title"},
                           {"id": "nope", "title": "Gone"},
                           {"id": "gpanel", "title": "Grammar again"}]
        clean = study_plan.coerce(raw)
        self.assertEqual(clean["sections"], [{"id": "gpanel", "title": "Grammar"}])
        self.assertIsNone(study_plan.coerce({"level": "B1", "sections": []}))
        self.assertIsNone(study_plan.coerce("not a plan"))

    def test_fingerprint_tracks_level_and_order(self):
        one = study_plan.build(PROFILES["a2-vocab"])
        two = study_plan.build(PROFILES["b1-grammar"])
        self.assertNotEqual(one["fingerprint"], two["fingerprint"])
        self.assertEqual(study_plan.fingerprint(PROFILES["a2-vocab"]), one["fingerprint"])


@unittest.skipUnless(shutil.which("node"), "node is needed to run the shipped copy")
class ParityTests(unittest.TestCase):
    def test_the_shipped_javascript_builds_the_same_plans(self):
        script = (
            "const fs = require('fs');"
            "const SP = require(process.argv[1]);"
            "const profiles = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));"
            "const out = {};"
            "Object.keys(profiles).forEach((k) => { out[k] = SP.build(profiles[k]); });"
            "process.stdout.write(JSON.stringify(out));"
        )
        with tempfile.TemporaryDirectory() as tmp:
            cases = Path(tmp) / "profiles.json"
            cases.write_text(json.dumps(PROFILES), encoding="utf-8")
            done = subprocess.run(
                ["node", "-e", script, str(ROOT / "web" / "study_plan.js"), str(cases)],
                capture_output=True, text=True, timeout=60,
            )
        self.assertEqual(done.returncode, 0, done.stderr[:600])
        shipped = json.loads(done.stdout)
        for name, result in PROFILES.items():
            self.assertEqual(shipped[name], study_plan.build(result),
                             f"{name} differs between Python and the shipped JS")


if __name__ == "__main__":
    unittest.main()
