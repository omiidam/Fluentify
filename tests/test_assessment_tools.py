"""The evidence tools must keep telling the truth as the app changes.

These tests do not re-verify the app; they pin the claims the tools make, so a
change that quietly turns practice speech into a scored skill, or C2 coverage
into a claim, fails here.
"""

from __future__ import annotations

import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


audio = _load("check_audio", ROOT / "tools" / "check_audio.py")
c2 = _load("c2_reference", ROOT / "tools" / "c2_reference.py")
pilot = _load("build_calibration_pilot", ROOT / "tools" / "build_calibration_pilot.py")
calibrate = _load("calibrate_assessment", ROOT / "tools" / "calibrate_assessment.py")


class AudioCapabilityTest(unittest.TestCase):
    def test_every_media_claim_still_holds(self):
        report = audio.audit()
        failures = [c for c in report["checks"] if not c["ok"]]
        self.assertEqual([], failures, failures)

    def test_speaking_is_practice_only_and_not_scored(self):
        report = audio.audit()
        self.assertEqual("practice-only", report["speaking"]["status"])
        self.assertFalse(report["speaking"]["scored"])
        self.assertFalse(report["speaking"]["can_assign_level"])

    def test_listening_is_admitted_to_be_device_voice(self):
        report = audio.audit()
        self.assertEqual("device-tts", report["listening"]["status"])
        self.assertFalse(report["listening"]["controlled_benchmark"])


class C2SuiteTest(unittest.TestCase):
    def test_the_suite_is_paired_and_labelled(self):
        suite = c2.load()
        code = c2.check(suite)
        self.assertEqual(0, code)
        for task in suite["tasks"]:
            labels = sorted(r["reference_label"] for r in task["responses"])
            self.assertEqual(["C1", "C2"], labels)
            for response in task["responses"]:
                self.assertTrue(response["reference_notes"].strip())

    def test_coverage_gaps_are_declared_not_hidden(self):
        suite = c2.load()
        tasks = {t["id"] for t in suite["tasks"]}
        covered = {a: [t for t in ids if t in tasks] for a, ids in c2.COVERAGE.items()}
        self.assertIn("complex language comprehension", covered)
        self.assertEqual([], covered["complex language comprehension"])
        # every other requested ability has at least one task
        for ability, ids in covered.items():
            if ability == "complex language comprehension":
                continue
            self.assertTrue(ids, ability)

    def test_analysis_needs_a_pair_to_say_separated(self):
        rows = [
            {"id": "a1", "task_id": "t", "reference_label": "C1", "predicted_level": "B2",
             "weighted_score": 4.0},
            {"id": "a2", "task_id": "t", "reference_label": "C2", "predicted_level": "C2",
             "weighted_score": 5.0},
            {"id": "b1", "task_id": "u", "reference_label": "C1", "predicted_level": "C1",
             "weighted_score": 4.1},
            {"id": "b2", "task_id": "u", "reference_label": "C2", "predicted_level": "B2",
             "weighted_score": 4.0},
        ]
        analysis = c2.analyse(rows)
        self.assertEqual(1, analysis["pairs_separated"])
        self.assertEqual(1, analysis["pairs_inverted"])
        self.assertIsNone(analysis["kappa"])


class CalibrationTest(unittest.TestCase):
    def test_the_pilot_is_reproducible_and_labelled_synthetic(self):
        first = pilot.build(seed=7, per_band=1)
        second = pilot.build(seed=7, per_band=1)
        self.assertEqual(first["checksum"], second["checksum"])
        self.assertTrue(first["synthetic"])
        self.assertIn("SYNTHETIC", first["caveat"])

    def test_small_samples_get_no_kappa_and_no_irt(self):
        data = pilot.build(seed=7, per_band=1)  # 5 learners
        stats = calibrate._pilot_stats(data)
        self.assertIsNone(stats["kappa"])
        self.assertIn("cannot support", stats["kappa_note"])
        for row in stats["item_rows"]:
            self.assertIsNone(row["discrimination"],
                              "5 learners must not produce a discrimination index")

    def test_difficulty_falls_across_bands_in_the_pilot(self):
        data = pilot.build(seed=20261206, per_band=4)
        stats = calibrate._pilot_stats(data)
        means = {}
        for row in stats["item_rows"]:
            if row["p"] is not None:
                means.setdefault(row["band"], []).append(row["p"])
        ordered = [sum(means[b]) / len(means[b]) for b in ("A1", "A2", "B1", "B2", "C1")]
        self.assertEqual(sorted(ordered, reverse=True), ordered)


if __name__ == "__main__":
    unittest.main()
