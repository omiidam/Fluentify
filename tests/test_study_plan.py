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


# Every provisional plan the card can show, keyed by the state that produces it.
FALLBACK_CONTEXTS = {
    "beginner": {},
    "declared-a1": {"declared": "A1"},
    "declared-b2": {"declared": "B2"},
    "returning": {"history": {"lessons": 6, "skills": {"reading": "A2",
                                                        "grammar": "B1"}}},
    "returning-resume": {"history": {"lessons": 2, "resume": True,
                                     "skills": {"listening": "A1"}}},
    "incomplete": {"incomplete": True},
    "unavailable": {"unavailable": True, "history": {"lessons": 2}},
}


class FallbackTests(unittest.TestCase):
    def test_every_state_is_classified_without_an_assessment(self):
        for name, ctx in FALLBACK_CONTEXTS.items():
            self.assertNotEqual(study_plan.classify(ctx), "assessment", name)
        self.assertEqual(study_plan.classify({}), "beginner")
        self.assertEqual(study_plan.classify({"declared": "B1"}), "declared")
        self.assertEqual(study_plan.classify({"incomplete": True}), "incomplete")
        self.assertEqual(study_plan.classify({"unavailable": True}), "unavailable")
        self.assertEqual(study_plan.classify({"history": {"lessons": 1}}), "returning")
        self.assertEqual(study_plan.classify({"result": PROFILES["b1-grammar"]}),
                         "assessment")

    def test_complete_beginner_gets_a_short_foundation_plan(self):
        plan = study_plan.fallback({})
        self.assertEqual(plan["type"], "fallback")
        self.assertEqual(plan["source"], "beginner")
        self.assertEqual(plan["title"], "Your Starter Study Plan")
        self.assertEqual(plan["action"], "start")
        self.assertEqual([s["id"] for s in plan["sections"]],
                         ["vpanel", "gpanel", "fpanel"])
        self.assertIsNone(plan["level"])

    def test_a_declared_level_orders_sections_but_is_not_reported(self):
        low = study_plan.fallback({"declared": "A1"})
        high = study_plan.fallback({"declared": "B2"})
        self.assertEqual([s["id"] for s in low["sections"]],
                         ["vpanel", "gpanel", "pathpanel"])
        self.assertIn("bpanel", [s["id"] for s in high["sections"]])
        self.assertGreater(len(high["sections"]), len(low["sections"]))
        self.assertIsNone(high["level"])

    def test_returning_learner_starts_with_the_course_and_the_hard_skill(self):
        plan = study_plan.fallback({"history": {"lessons": 6, "resume": True,
                                                "skills": {"reading": "A2",
                                                           "grammar": "B1"}}})
        ids = [s["id"] for s in plan["sections"]]
        self.assertEqual(ids[0], "pathpanel")
        self.assertIn("rdpanel", ids)
        self.assertIn("rpanel", ids)
        self.assertEqual(plan["title"], "Your Learning Path")

    def test_returning_learner_is_not_sent_back_to_mastered_ground(self):
        # a plan with no unfinished work and no recorded weakness must not invent
        # a lesson from the strongest skill
        plan = study_plan.fallback({"history": {"skills": {"grammar": "C1"}}})
        ids = [s["id"] for s in plan["sections"]]
        self.assertIn("rpanel", ids)
        self.assertEqual(ids.count("gpanel"), 1 if "gpanel" in ids else 0)

    def test_incomplete_assessment_asks_for_its_own_completion(self):
        plan = study_plan.fallback({"incomplete": True})
        self.assertEqual([s["id"] for s in plan["sections"]], ["lvlpanel"])
        self.assertEqual(plan["action"], "continue")
        self.assertEqual(plan["source"], "incomplete")

    def test_an_unreadable_result_falls_back_without_claiming_a_level(self):
        plan = study_plan.fallback({"unavailable": True,
                                    "history": {"lessons": 3,
                                                "skills": {"writing": "A2"}}})
        self.assertEqual(plan["source"], "unavailable")
        self.assertIsNone(plan["level"])
        self.assertEqual(plan["title"], "Your Learning Path")
        ids = [s["id"] for s in plan["sections"]]
        self.assertIn("fpanel", ids)

    def test_an_unchanged_state_keeps_the_saved_provisional_plan(self):
        plan, wrote = study_plan.prepare(None, user="ali", context={})
        self.assertTrue(wrote)
        plan["created"] = "2026-12-04T09:00:00Z"
        again, wrote = study_plan.prepare(None, existing=plan, user="ali", context={})
        self.assertFalse(wrote)
        self.assertEqual(again["created"], "2026-12-04T09:00:00Z")

    def test_completing_the_assessment_replaces_the_provisional_plan(self):
        provisional, _ = study_plan.prepare(None, user="ali", context={})
        verified, wrote = study_plan.prepare(PROFILES["b1-grammar"], existing=provisional,
                                             user="ali")
        self.assertTrue(wrote)
        self.assertEqual(verified["type"], "assessment")
        self.assertEqual(verified["source"], "assessment")
        self.assertNotEqual(verified["fingerprint"], provisional["fingerprint"])
        self.assertEqual(verified["level"], "B1")

    def test_a_saved_provisional_plan_survives_a_round_trip(self):
        plan = study_plan.fallback({"declared": "A2"})
        clean = study_plan.coerce(json.loads(study_plan.dump(plan)))
        self.assertEqual(clean["type"], "fallback")
        self.assertEqual(clean["source"], "declared")
        self.assertEqual([s["id"] for s in clean["sections"]],
                         [s["id"] for s in plan["sections"]])
        # an assessment plan without a level is not a plan
        self.assertIsNone(study_plan.coerce({"type": "assessment", "level": None,
                                             "sections": [{"id": "gpanel"}]}))


@unittest.skipUnless(shutil.which("node"), "node is needed to run the shipped copy")
class ParityTests(unittest.TestCase):
    def test_the_shipped_javascript_builds_the_same_plans(self):
        script = (
            "const fs = require('fs');"
            "const SP = require(process.argv[1]);"
            "const doc = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));"
            "const out = {build: {}, fallback: {}};"
            "Object.keys(doc.profiles).forEach((k) => {"
            "  out.build[k] = SP.build(doc.profiles[k]); });"
            "Object.keys(doc.contexts).forEach((k) => {"
            "  out.fallback[k] = SP.fallback(doc.contexts[k]); });"
            "process.stdout.write(JSON.stringify(out));"
        )
        with tempfile.TemporaryDirectory() as tmp:
            cases = Path(tmp) / "profiles.json"
            cases.write_text(json.dumps({"profiles": PROFILES,
                                         "contexts": FALLBACK_CONTEXTS}),
                             encoding="utf-8")
            done = subprocess.run(
                ["node", "-e", script, str(ROOT / "web" / "study_plan.js"), str(cases)],
                capture_output=True, text=True, timeout=60,
            )
        self.assertEqual(done.returncode, 0, done.stderr[:600])
        shipped = json.loads(done.stdout)
        for name, result in PROFILES.items():
            self.assertEqual(shipped["build"][name], study_plan.build(result),
                             f"{name} differs between Python and the shipped JS")
        for name, ctx in FALLBACK_CONTEXTS.items():
            self.assertEqual(shipped["fallback"][name], study_plan.fallback(ctx),
                             f"fallback {name} differs between Python and the JS")


@unittest.skipUnless(shutil.which("node"), "node is needed to run the shipped copy")
class AdoptionTests(unittest.TestCase):
    """The page has two plan writers; only one plan may survive a retake."""

    SCRIPT = (
        "const store = {};"
        "global.localStorage = {"
        "  getItem: (k) => (k in store ? store[k] : null),"
        "  setItem: (k, v) => { store[k] = String(v); },"
        "  removeItem: (k) => { delete store[k]; }};"
        "const SP = require(process.argv[1]);"
        "const A = {at: '2026-11-01T10:00:00.000Z', overall: 'B1',"
        "  skills: {grammar: {band: 'A1', share: 40}, listening: {band: 'A2', share: 44}}};"
        "const B = {at: '2026-12-02T10:00:00.000Z', overall: 'B2',"
        "  skills: {grammar: {band: 'B1', share: 55}, listening: {band: 'B1', share: 60}}};"
        "const server = (r) => ({type: 'assessment', level: r.overall, at: r.at,"
        "  source: 'deepseek', title: 'Personalized Study Plan', action: 'start',"
        "  sections: [{id: 'lpanel'}, {id: 'gpanel'}, {id: 'pathpanel'}],"
        "  fingerprint: 'assessment|' + r.overall + '|lpanel|gpanel|pathpanel'});"
        "const ids = (p) => (p ? p.sections.map((s) => s.id) : null);"
        "const out = {};"
        # an adopted order is kept, not rebuilt over
        "SP.ensure(A, 'ada', {});"
        "out.adopted = !!SP.adopt(server(A), A, 'ada');"
        "out.kept = ids(SP.ensure(A, 'ada', {}));"
        "out.keptSource = (SP.current() || {}).source;"
        # a retake replaces it, and a late answer about the old check is dropped
        "out.retaken = (SP.ensure(B, 'ada', {}) || {}).at;"
        "out.late = SP.adopt(server(A), A, 'ada');"
        "out.afterLate = (SP.current() || {}).at;"
        "out.afterLateSource = (SP.current() || {}).source;"
        # nothing stored means nothing to adopt
        "SP.clear();"
        "out.orphan = SP.adopt(server(A), A, 'ada');"
        # a plan that changes the level is refused
        "SP.ensure(A, 'ada', {});"
        "out.wrongLevel = SP.adopt(Object.assign(server(A), {level: 'B2'}), A, 'ada');"
        "out.afterWrong = (SP.current() || {}).level;"
        # a different learner's record is not overwritten
        "out.otherUser = SP.adopt(server(A), A, 'sam');"
        "process.stdout.write(JSON.stringify(out));"
    )

    def run_page(self):
        done = subprocess.run(
            ["node", "-e", self.SCRIPT, str(ROOT / "web" / "study_plan.js")],
            capture_output=True, text=True, timeout=60,
        )
        self.assertEqual(done.returncode, 0, done.stderr[:600])
        return json.loads(done.stdout)

    def test_an_adopted_order_is_not_rebuilt_over(self):
        out = self.run_page()
        self.assertTrue(out["adopted"])
        self.assertEqual(out["kept"], ["lpanel", "gpanel", "pathpanel"])
        self.assertEqual(out["keptSource"], "deepseek")

    def test_a_retake_replaces_the_plan_and_a_late_answer_cannot_undo_it(self):
        out = self.run_page()
        self.assertEqual(out["retaken"], "2026-12-02T10:00:00.000Z")
        self.assertIsNone(out["late"])
        self.assertEqual(out["afterLate"], "2026-12-02T10:00:00.000Z")
        self.assertNotEqual(out["afterLateSource"], "deepseek")

    def test_nothing_stored_means_nothing_to_adopt(self):
        self.assertIsNone(self.run_page()["orphan"])

    def test_a_plan_that_moves_the_level_is_refused(self):
        out = self.run_page()
        self.assertIsNone(out["wrongLevel"])
        self.assertEqual(out["afterWrong"], "B1")

    def test_another_learners_record_is_left_alone(self):
        self.assertIsNone(self.run_page()["otherUser"])


if __name__ == "__main__":
    unittest.main()
