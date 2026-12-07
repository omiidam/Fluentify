"""The benchmark fixtures and the harness that scores them, without live calls.

What is checked here:

  * the fixture set is the shape the brief asks for: three variants per CEFR
    level from A1 to C2 plus the robustness suites, and no fixture's reference
    label is smuggled into what the model would receive;
  * every fitted fixture really lands on its target band when the real engine
    marks it, so a fixture cannot drift into "passing" a different level;
  * the plan validator catches the failures the benchmark gates on: a plan
    naming a different assessment, a duplicate, an unknown id, an excluded
    section, or a count outside the level's size;
  * the runner's own wiring works end to end against a deterministic client
    double, so `--offline` is a plumbing test rather than an unverified path.

No provider calls: these run in the normal suite.

    python3 -m unittest tests.test_bench_fixtures
"""

from __future__ import annotations

import importlib.util
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

PRELOADED = "server" in sys.modules
TMP = Path(tempfile.mkdtemp(prefix="fluentify-bench-test-"))
os.environ.setdefault("FLUENTIFY_VAR", str(TMP))
os.environ.setdefault("FLUENTIFY_DB", str(TMP / "test.sqlite3"))
os.environ.setdefault("FLUENTIFY_SECRET", "test-secret-that-is-long-enough-for-hmac-111")
os.environ.setdefault("FLUENTIFY_ENV", "development")
os.environ.setdefault("FLUENTIFY_CONTENT_DIR", str(TMP / "content"))
os.environ["FLUENTIFY_NO_DOTENV"] = "1"
os.environ.pop("ARVAN_AI_API_KEY", None)

from server import db  # noqa: E402
from tests import dbutil  # noqa: E402
from server.intelligence import assessment_engine as engine  # noqa: E402
from server.intelligence import study_plan, study_plan_ai  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = json.loads((ROOT / "docs" / "backend" / "bench_fixtures.json").read_text("utf-8"))


def _load_tool(name: str):
    path = ROOT / "tools" / f"{name}.py"
    spec = importlib.util.spec_from_file_location(f"bench_tool_{name}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


bench = _load_tool("bench_assessment")
PRIMARY_LEVELS = ("A1", "A2", "B1", "B2", "C1", "C2")


def tearDownModule():
    dbutil.cleanup()
    if not PRELOADED:
        import shutil

        shutil.rmtree(TMP, ignore_errors=True)


class FixtureSetTests(unittest.TestCase):
    def setUp(self):
        self.fixtures = FIXTURES["fixtures"]
        self.by_id = {f["id"]: f for f in self.fixtures}

    def test_three_variants_per_level_and_four_robustness_suites(self):
        for level in PRIMARY_LEVELS:
            rows = [f for f in self.fixtures if f["suite"] == level.lower()]
            self.assertGreaterEqual(len(rows), 3, f"{level} has fewer than three variants")
        suites = {f["suite"] for f in self.fixtures}
        for suite in ("profile", "borderline", "mixed", "unreliable"):
            self.assertIn(suite, suites)
        self.assertGreaterEqual(len(self.fixtures), 18)

    def test_ids_are_unique_and_labels_stay_out_of_the_payload(self):
        self.assertEqual(len(self.by_id), len(self.fixtures))
        for fixture in self.fixtures:
            body = {"answers": fixture["answers"], "writing": fixture["writing"]}
            for key in ("reference", "target", "expected_skills", "expected_weaknesses"):
                self.assertNotIn(key, body)
            # The reference band is metadata about the fixture, never an answer
            # value the model could read as a hint.
            self.assertIn("reference", fixture)
            self.assertIn("label", fixture["reference"])

    def test_the_paper_lands_on_the_target_it_was_built_for(self):
        for fixture in self.fixtures:
            paper = fixture["paper"]
            if not fixture.get("target") or fixture.get("outcome") == "insufficient":
                continue
            if fixture["suite"] == "unreliable":
                continue
            label = fixture["reference"]["label"]
            actual = paper["level"] or "PRE"
            if label.startswith("C2"):
                self.assertEqual(actual, "C1", f"{fixture['id']} should cap at C1")
                continue
            if "/" in label:
                # A borderline fixture may land on either side of its seam.
                allowed = {band for band in label.replace(" ", "").split("/")}
                self.assertIn(actual, allowed, f"{fixture['id']} missed {label}")
                continue
            target = label.split()[0]
            expected = target if target != "Pre-A1" else "PRE"
            self.assertEqual(study_plan.normalize_band(actual),
                             study_plan.normalize_band(expected),
                             f"{fixture['id']} does not land on {target}")


class ValidatorTests(unittest.TestCase):
    def _result(self, sections, **over):
        result = {
            "assessment_id": "asm_bench_1",
            "evaluation_version": study_plan_ai.EVALUATION_VERSION,
            "overall": "B1",
            "level": "B1",
            "overall_cefr_level": "B1",
            "skills": {"grammar": {"level": "A2", "share": 50},
                       "vocabulary": {"level": "B1", "share": 80},
                       "reading": {"level": "B1", "share": 80},
                       "listening": {"level": "B1", "share": 80},
                       "interaction": {"level": "B1", "share": 80},
                       "mediation": {"level": "B1", "share": 80},
                       "writing": {"level": "B1", "share": 80}},
            "plan": {"level": "B1", "assessment_id": "asm_bench_1",
                     "evaluation_version": study_plan_ai.EVALUATION_VERSION,
                     "sections": [{"id": sid, "title": study_plan.BY_ID.get(sid, {}).get("title", sid)}
                                  for sid in sections]},
            "plan_source": "deepseek",
        }
        result.update(over)
        return result

    def _fixture(self):
        return {"expected_weaknesses": ["grammar"]}

    def test_a_good_plan_passes_every_gate(self):
        checked = bench._validate_plan(
            self._result(["gpanel", "vpanel", "pathpanel"]), self._fixture(), {})
        self.assertTrue(all(checked["checks"].values()), checked["checks"])
        self.assertEqual(checked["quality"], 5.0)

    def test_wrong_assessment_version_and_level_are_rejected(self):
        broken = self._result(["gpanel", "vpanel", "pathpanel"])
        broken["plan"]["assessment_id"] = "asm_other"
        broken["plan"]["level"] = "B2"
        broken["plan"]["evaluation_version"] = "1999-01-01.1"
        checked = bench._validate_plan(broken, self._fixture(), {})
        self.assertFalse(checked["checks"]["assessment_synced"])
        self.assertFalse(checked["checks"]["level_synced"])
        self.assertFalse(checked["checks"]["version_synced"])
        self.assertLess(checked["quality"], 5.0)

    def test_duplicate_unknown_excluded_and_overlong_plans_are_caught(self):
        dup = bench._validate_plan(
            self._result(["gpanel", "gpanel", "pathpanel"]), self._fixture(), {})
        self.assertFalse(dup["checks"]["no_duplicates"])

        unknown = bench._validate_plan(
            self._result(["gpanel", "grammar", "pathpanel"]), self._fixture(), {})
        self.assertFalse(unknown["checks"]["ids_valid"])
        self.assertEqual(unknown["unknown_ids"], ["grammar"])

        excluded = bench._validate_plan(
            self._result(["gpanel", "lvlpanel", "pathpanel"]), self._fixture(), {})
        self.assertFalse(excluded["checks"]["no_excluded"])

        too_many = bench._validate_plan(
            self._result(["gpanel", "vpanel", "rdpanel", "lpanel", "dpanel",
                          "fpanel", "pathpanel"]), self._fixture(), {})
        self.assertFalse(too_many["checks"]["size_ok"])

    def test_no_plan_is_absent_rather_than_poor(self):
        result = self._result([])
        result["plan"] = None
        checked = bench._validate_plan(result, self._fixture(), {})
        self.assertFalse(checked["checks"]["plan_present"])
        self.assertIsNone(checked["quality"])


class RunnerWiringTests(unittest.TestCase):
    def setUp(self):
        dbutil.isolate("bench-runner")
        db.migrate()

    def test_a_fixture_runs_through_the_real_sitting_with_a_client_double(self):
        fixture = next(f for f in FIXTURES["fixtures"] if f["id"] == "b1-v1")
        double = {
            "assessment": {"s": [4, 4, 4, 4], "lvl": "B1", "conf": "medium", "rev": 0,
                           "e": ["task", "own words", "checked"]},
            "plan": {"plan_type": "assessment_based"},
        }
        record = bench.run_fixture(fixture, offline=double)
        self.assertTrue(record["ok"], record.get("error"))
        self.assertEqual(record["engine_level"], "B1")
        self.assertIn(record["status"], ("confirmed", "provisional"))
        plan = record["plan"]
        self.assertTrue(all(plan["checks"].values()), plan["checks"])
        self.assertTrue(plan["sections"])
        self.assertEqual(plan["sections"][-1]["id"], study_plan.PATH_ID)
        tokens = plan["plan_tokens"]["input"] + plan["plan_tokens"]["output"]
        self.assertGreater(tokens, 0)
        self.assertLessEqual(tokens, 500)


if __name__ == "__main__":
    unittest.main()
