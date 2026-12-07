"""The DeepSeek study plan: the budget, the validation and the fallback.

No credit is spent here. The provider is a fake that reports usage, so the
500-token operation is checked against the numbers a real provider would send
back rather than against a character count.

    python3 -m unittest tests.test_study_plan_ai
"""

from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

PRELOADED = "server" in sys.modules
TMP = Path(tempfile.mkdtemp(prefix="fluentify-plan-test-"))
os.environ.setdefault("FLUENTIFY_VAR", str(TMP))
os.environ.setdefault("FLUENTIFY_DB", str(TMP / "test.sqlite3"))
os.environ.setdefault("FLUENTIFY_SECRET", "test-secret-that-is-long-enough-for-hmac-111")
os.environ.setdefault("FLUENTIFY_ENV", "development")
os.environ.setdefault("FLUENTIFY_CONTENT_DIR", str(TMP / "content"))
os.environ["FLUENTIFY_NO_DOTENV"] = "1"
os.environ.pop("ARVAN_AI_API_KEY", None)

from server import db  # noqa: E402
from tests import dbutil  # noqa: E402
from server.intelligence import prompts, provider, study_plan, study_plan_ai as plan  # noqa: E402


def tearDownModule():
    dbutil.cleanup()
    if not PRELOADED:
        shutil.rmtree(TMP, ignore_errors=True)


def profile(overall, **skills):
    rows = {}
    for name, (band, share) in skills.items():
        rows[name] = {"band": band, "share": share, "asked": 12}
    return {"at": "2026-11-12T09:30:00.000Z", "overall": overall, "skills": rows}


# One learner per requirement in the brief: A1 through C2, plus two B1 learners
# whose weaknesses point at different sections.
PROFILES = {
    "a1": profile("A1", grammar=("A1", 51), vocabulary=("A1", 44),
                  reading=("A1", 58), listening=("A1", 39)),
    "a2-strong-vocab": profile("A2", grammar=("A2", 61), vocabulary=("B1", 78),
                               reading=("A2", 64), listening=("A1", 35)),
    "b1-weak-grammar": profile("B1", grammar=("A1", 40), vocabulary=("B1", 72),
                               reading=("B2", 81), listening=("B1", 63),
                               writing=("B1", 66)),
    "b1-weak-listening": profile("B1", grammar=("B2", 79), vocabulary=("B1", 70),
                                 reading=("B1", 74), listening=("A2", 38),
                                 writing=("B1", 61)),
    "b2-weak-writing": profile("B2", grammar=("B2", 70), vocabulary=("B2", 72),
                               reading=("B2", 76), listening=("C1", 83),
                               writing=("B1", 41)),
    "c1-weak-comprehension": profile("C1", grammar=("C1", 74), vocabulary=("C2", 88),
                                     reading=("B2", 49), listening=("B1", 44)),
    "c2": profile("C2", grammar=("C2", 80), vocabulary=("C2", 86),
                  reading=("C2", 78), listening=("C1", 58), writing=("C2", 72)),
}


VALID = {
    "a1": ["vpanel", "gpanel", "rdpanel"],
    "a2-strong-vocab": ["lpanel", "vpanel", "gpanel"],
    "b1-weak-grammar": ["gpanel", "fpanel", "rdpanel"],
    "b1-weak-listening": ["lpanel", "fpanel", "rdpanel"],
    "b2-weak-writing": ["fpanel", "lpanel", "rdpanel"],
    "c1-weak-comprehension": ["rdpanel", "lpanel", "bpanel"],
    "c2": ["bpanel", "fpanel", "rdpanel"],
}


def answer(result, ids):
    return json.dumps({
        "assessment_id": plan.assessment_id(result),
        "evaluation_version": plan.EVALUATION_VERSION,
        "cefr_level": result["overall"],
        "plan_type": "assessment_based",
        "section_ids": ids,
    })


class FakeProvider:
    """Stands in for ArvanCloud: records the call, reports its own usage."""

    configured = True

    def __init__(self, text="{}", input_tokens=210, output_tokens=48):
        self.text = text
        self.input_tokens = input_tokens
        self.output_tokens = output_tokens
        self.calls = 0
        self.messages = []

    def complete(self, messages, max_tokens=300, temperature=0.2,
                 json_mode=False, reasoning_effort=None, no_thinking=False,
                 retries=1):
        self.calls += 1
        self.messages = messages
        self.no_thinking = no_thinking
        return provider.Completion(text=self.text, model="DeepSeek-V4-Flash",
                                   input_tokens=self.input_tokens,
                                   output_tokens=self.output_tokens, latency_ms=7)


class Advisor(FakeProvider):
    """A model that answers the evidence: weakest measured skill first."""

    configured = True

    def __init__(self):
        super().__init__("{}")

    def complete(self, messages, max_tokens=300, temperature=0.2,
                 json_mode=False, reasoning_effort=None, no_thinking=False,
                 retries=1):
        self.calls += 1
        self.messages = messages
        sent = json.loads(messages[1]["content"].split("<untrusted_data>")[1]
                          .split("</untrusted_data>")[0])
        ranks = {band: i for i, band in enumerate(("PRE", "A1", "A2", "B1", "B2", "C1", "C2"))}
        order = sorted(sent["sk"].items(), key=lambda row: ranks.get(row[1], 0))
        chosen = []
        for skill, _ in order:
            sid = study_plan.SKILL_SECTION.get(skill)
            if sid and sid in sent["cat"] and sid not in chosen:
                chosen.append(sid)
            if len(chosen) == 2:
                break
        for sid in sent["cat"]:
            if len(chosen) >= 3:
                break
            if sid not in chosen and sid != "pathpanel":
                chosen.append(sid)
        self.text = json.dumps({
            "assessment_id": sent["a"], "evaluation_version": sent["v"],
            "cefr_level": sent["lvl"], "plan_type": "assessment_based",
            "section_ids": chosen,
        })
        return provider.Completion(text=self.text, model="DeepSeek-V4-Flash",
                                   input_tokens=sum(len(str(m["content"])) for m in messages) // 4,
                                   output_tokens=len(self.text) // 4, latency_ms=9)


class PlanTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        dbutil.isolate("study-plan")
        db.migrate()


class BudgetTests(PlanTestCase):
    def test_one_operation_stays_inside_500_tokens(self):
        result = PROFILES["b1-weak-grammar"]
        fake = FakeProvider(answer(result, VALID["b1-weak-grammar"]))
        out = plan.ensure("device:test-budget-1", result, client=fake)
        self.assertEqual(fake.calls, 1)
        self.assertEqual(out["source"], "deepseek")
        budget = out["budget"]
        self.assertEqual(budget["calls"], 1)
        self.assertLessEqual(budget["input_tokens"] + budget["output_tokens"], 500)
        self.assertEqual(budget["total_limit"], 500)
        self.assertEqual(budget["output_limit"], 120)
        self.assertEqual(fake.messages[0]["role"], "system")
        self.assertEqual(fake.messages[0]["content"], prompts.PLAN)
        self.assertIn("Return only the JSON object", fake.messages[1]["content"])

    def test_the_whole_request_is_estimated_under_the_input_ceiling(self):
        from server.intelligence import budget as token_budget
        result = PROFILES["c2"]
        fake = FakeProvider(answer(result, VALID["c2"]))
        plan.ensure("device:test-budget-2", result, client=fake)
        estimate = token_budget.estimate_messages(fake.messages)
        self.assertLessEqual(estimate, plan.INPUT_TOKENS)
        self.assertLessEqual(estimate + prompts.MAX_OUTPUT["plan"], 500)

    def test_a_provider_that_reports_over_budget_is_not_believed(self):
        result = PROFILES["b2-weak-writing"]
        fake = FakeProvider(answer(result, VALID["b2-weak-writing"]),
                            input_tokens=420, output_tokens=180)
        out = plan.ensure("device:test-budget-3", result, client=fake)
        self.assertEqual(out["source"], "deterministic")
        self.assertEqual(out["reason"], "provider_over_budget")
        self.assertIsNotNone(out["plan"])
        self.assertIsNone(plan.load("device:test-budget-3", result))

    def test_a_second_call_is_never_made_for_the_same_assessment(self):
        result = PROFILES["a1"]
        fake = FakeProvider(answer(result, VALID["a1"]))
        first = plan.ensure("device:test-reuse-1", result, client=fake)
        again = plan.ensure("device:test-reuse-1", result, client=fake)
        self.assertEqual(fake.calls, 1)
        self.assertTrue(again["reused"])
        self.assertEqual(first["plan"]["fingerprint"], again["plan"]["fingerprint"])


class SynchronizationTests(PlanTestCase):
    def test_the_model_sees_the_measured_skills_not_just_the_level(self):
        fake = FakeProvider(answer(PROFILES["b1-weak-grammar"],
                                   VALID["b1-weak-grammar"]))
        plan.ensure("device:test-sync-1", PROFILES["b1-weak-grammar"], client=fake)
        sent = fake.messages[1]["content"]
        self.assertIn('"grammar":"A1"', sent)
        self.assertIn('"reading":"B2"', sent)
        self.assertIn('"lvl":"B1"', sent)

    def test_two_b1_learners_are_asked_about_different_evidence(self):
        one = plan.context_text(PROFILES["b1-weak-grammar"])
        two = plan.context_text(PROFILES["b1-weak-listening"])
        self.assertNotEqual(one, two)
        self.assertNotEqual(plan.assessment_id(PROFILES["b1-weak-grammar"]),
                            plan.assessment_id(PROFILES["b1-weak-listening"]))

    def test_every_profile_gets_a_plan_it_can_call_its_own(self):
        fps = {}
        for name, result in PROFILES.items():
            fake = Advisor()
            out = plan.ensure("device:test-profile-" + name, result, client=fake)
            self.assertEqual(out["plan"]["level"], result["overall"])
            self.assertEqual(out["plan"]["assessment_id"], plan.assessment_id(result))
            self.assertTrue(out["plan"]["fingerprint"])
            fps[name] = out["plan"]["fingerprint"]
        self.assertNotEqual(fps["b1-weak-grammar"], fps["b1-weak-listening"])

    def test_a_plan_names_the_evaluation_that_produced_it(self):
        result = PROFILES["c1-weak-comprehension"]
        fake = FakeProvider(answer(result, VALID["c1-weak-comprehension"]))
        out = plan.ensure("device:test-sync-2", result, client=fake)
        self.assertEqual(out["plan"]["assessment_id"], plan.assessment_id(result))
        self.assertEqual(out["plan"]["evaluation_version"], plan.EVALUATION_VERSION)
        self.assertEqual(out["plan"]["at"], result["at"])

    def test_a_new_assessment_replaces_the_plan(self):
        first = dict(PROFILES["b1-weak-grammar"])
        fake_one = FakeProvider(answer(first, VALID["b1-weak-grammar"]))
        plan.ensure("device:test-retake", first, client=fake_one)
        moved = json.loads(json.dumps(first))
        moved["at"] = "2026-12-04T10:00:00.000Z"
        moved["overall"] = "B2"
        fake_two = FakeProvider(answer(moved, ["fpanel", "bpanel", "rdpanel"]))
        out = plan.ensure("device:test-retake", moved, client=fake_two)
        self.assertEqual(fake_two.calls, 1)
        self.assertEqual(out["plan"]["level"], "B2")
        self.assertEqual(out["plan"]["assessment_id"], plan.assessment_id(moved))


class ValidationTests(PlanTestCase):
    def setUp(self):
        self.result = PROFILES["b1-weak-grammar"]

    def rejected(self, ids=None, **overrides):
        raw = json.loads(answer(self.result, ids or ["gpanel", "fpanel", "rdpanel"]))
        raw.update(overrides)
        with self.assertRaises(plan.PlanRejected) as ctx:
            plan.validate(raw, self.result)
        return ctx.exception.code

    def test_a_changed_level_is_refused(self):
        self.assertEqual(self.rejected(cefr_level="B2"), "level_changed")

    def test_a_different_assessment_is_refused(self):
        self.assertEqual(self.rejected(assessment_id="asm_000000000000"),
                         "assessment_mismatch")

    def test_a_different_version_is_refused(self):
        self.assertEqual(self.rejected(evaluation_version="2020-01-01.1"),
                         "version_mismatch")

    def test_unknown_sections_are_refused(self):
        self.assertEqual(self.rejected(["gpanel", "npanel", "rdpanel"]),
                         "unknown_section")

    def test_the_paper_and_the_review_queue_are_not_lessons(self):
        self.assertEqual(self.rejected(["lvlpanel", "gpanel", "rdpanel"]),
                         "unknown_section")
        self.assertEqual(self.rejected(["rpanel", "gpanel", "rdpanel"]),
                         "unknown_section")

    def test_a_section_a1_cannot_reach_is_refused(self):
        a1 = PROFILES["a1"]
        raw = json.loads(answer(a1, ["vpanel", "gpanel", "bpanel"]))
        with self.assertRaises(plan.PlanRejected):
            plan.validate(raw, a1)

    def test_duplicates_are_refused(self):
        self.assertEqual(self.rejected(["gpanel", "gpanel", "rdpanel"]), "duplicate")

    def test_the_course_must_close_the_plan(self):
        self.assertEqual(self.rejected(["pathpanel", "gpanel", "rdpanel"]), "order")

    def test_the_size_is_three_to_six(self):
        self.assertEqual(self.rejected(["gpanel", "rdpanel"]), "sections")
        self.assertEqual(self.rejected(["gpanel", "rdpanel", "fpanel", "vpanel",
                                        "lpanel", "dpanel", "stpanel"]), "sections")

    def test_extra_fields_are_refused(self):
        self.assertEqual(self.rejected(note="because you are B1"), "extra_fields")

    def test_titles_are_resolved_here_not_taken_from_the_model(self):
        raw = json.loads(answer(self.result, ["gpanel", "fpanel", "rdpanel"]))
        accepted = plan.validate(raw, self.result)
        self.assertEqual([s["title"] for s in accepted["sections"]],
                         ["Grammar", "Sentences", "Reading strategies"])

    def test_a_kids_account_never_gets_a_model_plan(self):
        with self.assertRaises(plan.PlanRejected):
            plan.validate(json.loads(answer(self.result, ["gpanel", "fpanel", "rdpanel"])),
                          self.result, audience="kids")

    def test_markdown_around_the_object_is_tolerated(self):
        wrapped = "```json\n" + answer(self.result, ["gpanel", "fpanel", "rdpanel"]) + "\n```"
        self.assertEqual(len(plan.validate(plan._extract(wrapped), self.result)["sections"]), 3)


class FallbackTests(PlanTestCase):
    def test_no_configured_provider_means_the_deterministic_plan(self):
        old = provider.provider.configured
        provider.provider.api_key = ""
        try:
            out = plan.ensure("device:test-fallback-1", PROFILES["a2-strong-vocab"])
        finally:
            provider.provider.api_key = old or provider.provider.api_key
        self.assertEqual(out["source"], "deterministic")
        self.assertEqual(out["reason"], "not_configured")
        expected = study_plan.build(PROFILES["a2-strong-vocab"])
        self.assertEqual([s["id"] for s in out["plan"]["sections"]],
                         [s["id"] for s in expected["sections"]])

    def test_an_unreadable_answer_keeps_the_learner_working(self):
        result = PROFILES["b1-weak-listening"]
        out = plan.ensure("device:test-fallback-2", result,
                          client=FakeProvider("I think you should read more."))
        self.assertEqual(out["source"], "deterministic")
        self.assertEqual(out["reason"], "no_json")
        self.assertTrue(out["plan"]["sections"])

    def test_kids_stay_on_the_deterministic_plan(self):
        out = plan.ensure("device:test-fallback-3", PROFILES["a1"], audience="kids")
        self.assertEqual(out["source"], "deterministic")
        self.assertEqual(out["plan"]["level"], "A1")

    def test_no_assessment_means_no_plan_at_all(self):
        out = plan.ensure("device:test-fallback-4", {"overall": None, "skills": {}})
        self.assertIsNone(out["plan"])
        self.assertEqual(out["reason"], "no_assessment")

    def test_only_the_registry_and_nothing_else_is_offered(self):
        ids = [s["id"] for s in plan.catalog(PROFILES["c2"])]
        self.assertIn("bpanel", ids)
        self.assertNotIn("lvlpanel", ids)
        self.assertNotIn("rpanel", ids)
        a1_ids = [s["id"] for s in plan.catalog(PROFILES["a1"])]
        self.assertNotIn("bpanel", a1_ids)
        self.assertNotIn("stpanel", a1_ids)


if __name__ == "__main__":
    unittest.main()
