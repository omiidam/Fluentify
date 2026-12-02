"""Assessment engine and examiner-contract tests. No provider credit is spent."""

from __future__ import annotations

import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

TMP = Path(tempfile.mkdtemp(prefix="fluentify-assessment-test-"))
os.environ["FLUENTIFY_VAR"] = str(TMP)
os.environ["FLUENTIFY_DB"] = str(TMP / "test.sqlite3")
os.environ["FLUENTIFY_SECRET"] = "test-secret-that-is-long-enough-for-hmac-222"
os.environ["FLUENTIFY_ENV"] = "development"
os.environ["FLUENTIFY_CONTENT_DIR"] = str(TMP / "content")
os.environ["FLUENTIFY_NO_DOTENV"] = "1"
os.environ.pop("ARVAN_AI_API_KEY", None)

from server import auth, db  # noqa: E402
from server.auth import ApiError  # noqa: E402
from server.intelligence import (assessment, assessment_engine as engine,  # noqa: E402
                                 assessment_sessions, benchmark, provider)
from server.intelligence import prompts  # noqa: E402


def tearDownModule():
    shutil.rmtree(TMP, ignore_errors=True)


class FakeProvider:
    configured = True

    def __init__(self, text="{}"):
        self.text = text
        self.calls = 0

    def complete(self, messages, max_tokens=300, temperature=0.2,
                 json_mode=False, reasoning_effort=None, retries=1):
        self.calls += 1
        return provider.Completion(text=self.text, model="DeepSeek-V4-Flash",
                                   input_tokens=120, output_tokens=40, latency_ms=3)


def correct_answer(item):
    if item["kind"] in ("mcq", "error"):
        return item["answer"]
    return item["accept"][0]


class EngineTests(unittest.TestCase):
    def test_bank_matches_approved_blueprint(self):
        bank = engine.bank()
        self.assertEqual(len(bank["items"]), 67)
        self.assertEqual(len(engine.band_ids("A1")) + len(engine.band_ids("A2"))
                         + len(engine.band_ids("B1")) + len(engine.band_ids("B2"))
                         + len(engine.band_ids("C1")), 60)
        self.assertEqual(sum(1 for i in bank["items"] if i["skill"] == "writing"), 5)

    def test_public_item_never_leaks_answer_or_accept(self):
        item = next(i for i in engine.bank()["items"] if i["kind"] == "mcq")
        public = engine.public_item(item)
        self.assertNotIn("answer", public)
        self.assertNotIn("accept", public)
        self.assertNotIn("why", public)

    def test_objective_marking_is_exact(self):
        mcq = next(i for i in engine.bank()["items"] if i["kind"] == "mcq")
        self.assertTrue(engine.is_correct(mcq, mcq["answer"]))
        self.assertFalse(engine.is_correct(mcq, "999"))
        typed = next(i for i in engine.bank()["items"] if i["kind"] == "transform")
        self.assertTrue(engine.is_correct(typed, typed["accept"][0]))
        self.assertFalse(engine.is_correct(typed, "definitely wrong"))

    def test_route_only_opens_upper_bands_on_core_mastery(self):
        state = engine.new_state()
        self.assertEqual(engine.route(state["answers"]), ["A1", "A2", "B1"])
        for item_id in engine.expected_ids(state["answers"]):
            item = engine.item_by_id(item_id)
            state["answers"][item_id] = correct_answer(item)
        self.assertEqual(engine.route(state["answers"]), ["A1", "A2", "B1", "B2"])
        for item_id in engine.band_ids("B2"):
            state["answers"][item_id] = correct_answer(engine.item_by_id(item_id))
        self.assertEqual(engine.route(state["answers"]), ["A1", "A2", "B1", "B2", "C1"])

    def test_writing_rubric_is_deterministic(self):
        item = next(i for i in engine.bank()["items"] if i["skill"] == "writing")
        mark = engine.mark_writing(item, "I like my school. It is very big. We play football.")
        self.assertEqual(mark["total"], 4)
        self.assertGreaterEqual(mark["points"], 2)
        empty = engine.mark_writing(item, "")
        self.assertEqual(empty["points"], 0)

    def test_incomplete_session_is_provisional_not_a_guess(self):
        state = engine.new_state()
        summary = engine.summary(state)
        self.assertEqual(summary["status"], "insufficient")
        self.assertIsNone(summary["skills"]["grammar"]["band"])
        self.assertIn("unanswered", " ".join(summary["missing_evidence"]))

    def test_core_route_still_contains_five_writing_tasks(self):
        state = engine.new_state()
        seen_writing = []
        for _ in range(60):
            item = engine.next_item(state)
            if not item:
                break
            source = engine.item_by_id(item["id"])
            if source["skill"] == "writing":
                seen_writing.append(item["id"])
                engine.submit(state, item["id"],
                              "This is a short writing answer with a clear reason.")
            elif source["kind"] in ("mcq", "error"):
                engine.submit(state, item["id"], -1)
            else:
                engine.submit(state, item["id"], "wrong")
        self.assertEqual(len(seen_writing), 5)
        self.assertTrue(engine.summary(state)["complete"])

    def test_full_correct_paper_reaches_c1_and_stops(self):
        state = engine.new_state()
        for _ in range(100):
            item = engine.next_item(state)
            if not item:
                break
            source = engine.item_by_id(item["id"])
            answer = ("I write clearly and link my ideas because the task needs reasons."
                      if source["skill"] == "writing" else correct_answer(source))
            engine.submit(state, item["id"], answer)
        result = engine.summary(state)
        self.assertTrue(result["complete"])
        self.assertTrue(result["feedback"]["summary"])
        self.assertEqual(result["overall"], "C1")
        self.assertEqual(result["status"], "confirmed")
        self.assertEqual(engine.progress(state)["remaining"], 0)
        self.assertTrue(engine.progress(state)["should_stop"])

    def test_next_item_respects_open_route(self):
        state = engine.new_state()
        first = engine.next_item(state)
        self.assertEqual(first["band"], "A1")
        later = engine.expected_ids(state["answers"])[1]
        with self.assertRaises(ApiError):
            engine.submit(state, later, "x")


class SessionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        db._INITIALISED = False
        db.migrate()
        cls.user = auth.register({"name": "Test Learner", "username": "assessuser",
                                  "email": "assess@example.com", "password": "Strong-Pass1!",
                                  "age": 30})
        with db.db() as conn:
            cls.row = conn.execute("SELECT * FROM users WHERE id=?",
                                   (cls.user["user"]["id"],)).fetchone()

    def test_start_answer_resume_and_finish(self):
        session = assessment_sessions.create(self.row, {"purpose": "placement"})
        self.assertEqual(session["next_item"]["band"], "A1")
        answer = assessment_sessions.answer(self.row, session["id"], {
            "item_id": session["next_item"]["id"],
            "answer": correct_answer(engine.item_by_id(session["next_item"]["id"]))})
        self.assertTrue(answer["correct"])
        self.assertNotEqual(answer["next_item"]["id"], session["next_item"]["id"])
        resumed = assessment_sessions.get(self.row, session["id"])
        self.assertEqual(resumed["progress"]["answered"], 1)
        finished = assessment_sessions.finish(self.row, session["id"])
        self.assertEqual(finished["status"], "insufficient")
        self.assertIsNone(finished["overall"])

    def test_session_is_private_to_its_owner(self):
        session = assessment_sessions.create(self.row, {})
        with self.assertRaises(ApiError) as caught:
            assessment_sessions.get({"id": "someone-else"}, session["id"])
        self.assertEqual(caught.exception.status, 404)


class ExaminerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        db._INITIALISED = False
        db.migrate()
        cls.user = auth.register({"name": "Writer One", "username": "writerone",
                                  "email": "writer1@example.com", "password": "Strong-Pass1!",
                                  "age": 28})
        with db.db() as conn:
            cls.row = conn.execute("SELECT * FROM users WHERE id=?",
                                   (cls.user["user"]["id"],)).fetchone()

    def _payload(self, text):
        return {"task": "Write about a place you visited and why it mattered.",
                "response": text, "target_level": "B1"}

    def test_insufficient_response_never_calls_the_model(self):
        fake = FakeProvider()
        with mock.patch.object(provider, "provider", fake):
            result = assessment.evaluate(self.row, self._payload("I don't know."))
        self.assertEqual(fake.calls, 0)
        self.assertEqual(result["availability"], "insufficient")
        self.assertIsNone(result["engine"]["final_level"])

    def test_oversized_assessment_is_rejected_without_a_model_call(self):
        fake = FakeProvider()
        with mock.patch.object(provider, "provider", fake):
            with self.assertRaises(ApiError) as caught:
                assessment.evaluate(self.row, self._payload("word " * 1200))
        self.assertEqual(caught.exception.status, 413)
        self.assertEqual(caught.exception.code, "assessment_input_too_long")
        self.assertEqual(fake.calls, 0)

    def test_empty_model_content_falls_back_to_local_rubric_with_usage(self):
        class EmptyProvider:
            configured = True
            calls = 0

            def complete(self, messages, max_tokens=300, temperature=0.2,
                         json_mode=False, reasoning_effort=None, retries=1):
                self.calls += 1
                raise provider.LlmError(
                    "malformed_response", "empty content", input_tokens=260,
                    output_tokens=300)

        fake = EmptyProvider()
        response = ("Two summers ago I travelled to Tabriz with my cousin and we walked "
                    "through the old market. The architecture was impressive, and the "
                    "food was memorable.")
        with mock.patch.object(provider, "provider", fake):
            result = assessment.evaluate(self.row, self._payload(response))
        self.assertEqual(fake.calls, 1)
        self.assertEqual(result["availability"], "local_rubric")
        self.assertEqual(result["budget"]["calls"], 1)
        self.assertEqual(result["budget"]["output_tokens"], 300)
        self.assertEqual(result["budget"]["fallback_reason"], "model_output_unusable")
        self.assertLessEqual(result["budget"]["input_tokens"], 300)
        self.assertLessEqual(result["budget"]["output_tokens"], 300)

    def test_invented_evidence_is_dropped_and_flagged(self):
        response = ("Last year I visited Isfahan with my family and we stayed near the river. "
                    "The bridges were beautiful, although the weather was very hot.")
        fake = FakeProvider(json.dumps({
            "validity": "sufficient",
            "scores": {"task_achievement": 4, "coherence": 4,
                       "vocabulary": 3, "grammar": 4},
            "evidence": [{"criterion": "grammar",
                          "response_excerpt": "I have visited Paris",
                          "observation": "invented"}],
            "errors": [], "strengths": ["clear narrative"],
            "development": ["more varied linking"],
            "confidence": "high", "needs_human_review": False}))
        with mock.patch.object(provider, "provider", fake):
            result = assessment.evaluate(self.row, self._payload(response))
        self.assertEqual(result["evaluation"]["evidence"], [])
        self.assertTrue(result["evaluation"]["needs_human_review"])
        self.assertTrue(result["engine"]["human_review"])

    def test_identical_response_reuses_validated_evaluation(self):
        response = ("I have studied English for five years, so I can explain my ideas "
                    "clearly. However, I still find fast conversations difficult.")
        fake = FakeProvider(json.dumps({
            "validity": "sufficient",
            "scores": {"task_achievement": 4, "coherence": 3,
                       "vocabulary": 3, "grammar": 3},
            "evidence": [{"criterion": "grammar",
                          "response_excerpt": "I have studied English for five years",
                          "observation": "correct present perfect"}],
            "errors": ["still find fast conversations difficult -> still find fast conversations difficult to follow"],
            "strengths": ["clear main idea"], "development": ["range"],
            "estimated_level": "B1", "confidence": "high"}))
        with mock.patch.object(provider, "provider", fake):
            first = assessment.evaluate(self.row, self._payload(response))
            second = assessment.evaluate(self.row, self._payload(response))
        self.assertEqual(fake.calls, 1)
        self.assertFalse(first["cached"])
        self.assertTrue(second["cached"])
        self.assertEqual(second["engine"]["final_level"], "B1")
        self.assertEqual(second["evaluation_id"], first["evaluation_id"])

    def test_targets_cover_pre_a1_and_c2(self):
        self.assertEqual(assessment.normalize_target("Pre-A1"), "PRE")
        self.assertEqual(assessment.normalize_target("c2"), "C2")
        self.assertIn("C2", assessment.descriptors("C2"))
        high = {"validity": "sufficient", "scores": {
            "task_achievement": 5, "coherence": 5, "vocabulary": 5, "grammar": 5},
            "needs_human_review": False, "confidence_score": 0.9}
        self.assertEqual(assessment.engine_level(high, "C2")["final_level"], "C2")
        low = dict(high, scores={"task_achievement": 1, "coherence": 1,
                                 "vocabulary": 1, "grammar": 1})
        self.assertEqual(assessment.engine_level(low, "PRE")["final_level"], "PRE")

    def test_prompt_contains_only_relevant_descriptors_and_no_answer_key(self):
        text = prompts.ASSESSMENT
        self.assertNotIn("answer key", text.lower())
        descriptor = assessment.descriptors("B1")
        self.assertIn("B1", descriptor)
        self.assertNotIn("C1", descriptor)
        rubric, _ = assessment.rubric_text("B1")
        self.assertLess(len(rubric), 1500)

    def test_benchmark_metrics(self):
        perfect = benchmark.agreement([("A1", "A1"), ("B1", "B1"), ("C1", "C1")])
        self.assertEqual(perfect["exact"], 1.0)
        self.assertEqual(perfect["kappa"], 1.0)
        adjacent = benchmark.agreement([("A1", "A2"), ("B1", "B2")])
        self.assertEqual(adjacent["within_one"], 1.0)
        self.assertLess(adjacent["kappa"], 1.0)
        report = benchmark.report([
            {"human": "B1", "predicted": "B1", "scores": {"grammar": 3},
             "human_scores": {"grammar": 3}, "input_tokens": 100, "output_tokens": 20}])
        self.assertEqual(report["criteria"]["grammar"]["mae"], 0.0)
        self.assertEqual(report["tokens"], 120)


if __name__ == "__main__":
    unittest.main()
