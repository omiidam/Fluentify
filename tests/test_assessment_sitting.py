"""The finished sitting: Python re-marks it, DeepSeek reads it, both are stored.

No API credit is spent: the provider is a fake that reports usage, and every
sitting here is built from the real approved bank so the recomputed level is
the engine's own arithmetic rather than a fixture's opinion.

    python3 -m unittest tests.test_assessment_sitting
"""

from __future__ import annotations

import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

PRELOADED = "server" in sys.modules
TMP = Path(tempfile.mkdtemp(prefix="fluentify-sitting-test-"))
os.environ.setdefault("FLUENTIFY_VAR", str(TMP))
os.environ.setdefault("FLUENTIFY_DB", str(TMP / "test.sqlite3"))
os.environ.setdefault("FLUENTIFY_SECRET", "test-secret-that-is-long-enough-for-hmac-111")
os.environ.setdefault("FLUENTIFY_ENV", "development")
os.environ.setdefault("FLUENTIFY_CONTENT_DIR", str(TMP / "content"))
os.environ["FLUENTIFY_NO_DOTENV"] = "1"
os.environ.pop("ARVAN_AI_API_KEY", None)

from server import db  # noqa: E402
from tests import dbutil  # noqa: E402
from server.auth import ApiError  # noqa: E402
from server.intelligence import assessment_engine as engine  # noqa: E402
from server.intelligence import assessment_sitting as sitting  # noqa: E402
from server.intelligence import budget as token_budget  # noqa: E402
from server.intelligence import prompts, provider  # noqa: E402


def tearDownModule():
    dbutil.cleanup()
    if not PRELOADED:
        shutil.rmtree(TMP, ignore_errors=True)


OWNER = "device:sitting-test-"
AT = "2026-12-06T09:15:00.000Z"


# A short piece that clears every band's visible rubric: enough words, enough
# sentences, a link from each band's list and no repeated slip.
PARAGRAPH = (
    "I think this subject is important because it touches my work and my daily life. "
    "Many people talk about it with their friends, and they learn something new every day. "
    "I try to read about it after work, but I am often tired in the evening. "
    "However, I still make time for it while I study at home. "
    "Although it is not easy, I keep going and I ask questions when I do not understand. "
    "Then I write a short note in my book so I can remember the main ideas. "
    "This habit may seem small, however it helps me a lot, and I am happy with it."
)


def right_answer(item: dict):
    if item.get("kind") in ("mcq", "error"):
        return int(item["answer"])
    accept = item.get("accept") or [""]
    return accept[0]


def wrong_answer(item: dict):
    if item.get("kind") in ("mcq", "error"):
        options = item.get("options") or []
        return (int(item["answer"]) + 1) % max(2, len(options))
    return "zzz"


def answers(bands) -> dict:
    """A paper where the named bands are answered correctly and the rest wrongly."""
    out = {}
    for band in engine.BANDS:
        for item_id in engine.band_ids(band):
            item = engine.item_by_id(item_id)
            out[item_id] = right_answer(item) if band in bands else wrong_answer(item)
    return out


def writing() -> dict:
    out = {}
    for item in engine.bank()["items"]:
        if item.get("skill") == "writing":
            out[item["id"]] = PARAGRAPH
    return out


class FakeProvider:
    configured = True

    def __init__(self, text: str):
        self.text = text
        self.calls = 0
        self.messages = []

    def complete(self, messages, max_tokens=300, temperature=0.2,
                 json_mode=False, reasoning_effort=None, retries=1, **kwargs):
        self.calls += 1
        self.messages = messages
        return provider.Completion(text=self.text, model="DeepSeek-V4-Flash",
                                   input_tokens=170, output_tokens=45, latency_ms=8)


def body(overall="B1", bands=("A1", "A2", "B1"), at=AT, with_writing=False) -> dict:
    payload = {"result": {"at": at, "overall": overall},
               "answers": answers(bands)}
    if with_writing:
        payload["writing"] = writing()
    return payload


def row(owner: str) -> dict | None:
    with db.db() as conn:
        found = conn.execute(
            "SELECT * FROM assessment_evaluations WHERE owner_key=?", (owner,)).fetchone()
    return dict(found) if found else None


class SittingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        dbutil.isolate("sitting")
        db.migrate()

    # ------------------------------------------------------------- the level

    def test_the_level_is_the_engines_not_the_pages(self):
        fake = FakeProvider('{"lvl":"B1","w":{"grammar":"tense choice"},"s":{"reading":"gist"}}')
        out = sitting.submit(OWNER + "level", body(overall="C1"), client=fake)
        self.assertEqual(out["overall_cefr_level"], "B1")
        self.assertEqual(out["status"], "provisional")
        self.assertIn("page C1", out["drift"] or "")
        self.assertEqual(out["skills"]["grammar"]["weaknesses"], ["tense choice"])
        self.assertEqual(out["skills"]["reading"]["strengths"], ["gist"])
        self.assertEqual(out["disagreement"], None)
        self.assertIn("grammar", out["skills_evaluated"])
        self.assertIn("speaking", out["skills_not_evaluated"])
        stored = row(OWNER + "level")
        self.assertEqual(stored["level"], "B1")
        self.assertEqual(stored["status"], "provisional")
        self.assertEqual(stored["owner_key"], OWNER + "level")

    def test_every_band_is_recomputed_from_the_answers(self):
        cases = {
            "A1": ("A1",),
            "A2": ("A1", "A2"),
            "B1": ("A1", "A2", "B1"),
            "B2": ("A1", "A2", "B1", "B2"),
            "C1": ("A1", "A2", "B1", "B2", "C1"),
        }
        fake = FakeProvider('{}')
        for index, (level, bands) in enumerate(sorted(cases.items())):
            with self.subTest(level=level):
                out = sitting.submit(
                    f"{OWNER}band{index}", body(overall=level, bands=bands,
                                                at=f"2026-12-06T10:0{index}:00.000Z"),
                    client=fake)
                self.assertEqual(out["overall_cefr_level"], level)
        weak = sitting.submit(f"{OWNER}band-pre", body(overall="A1", bands=(),
                                                      at="2026-12-06T10:09:00.000Z"),
                              client=fake)
        self.assertEqual(weak["overall_cefr_level"], "Pre-A1")

    def test_a_complete_paper_is_confirmed(self):
        fake = FakeProvider('{}')
        out = sitting.submit(OWNER + "conf", body(overall="C1", bands=tuple(engine.BANDS),
                                                  at="2026-12-06T10:11:00.000Z",
                                                  with_writing=True), client=fake)
        self.assertEqual(out["overall_cefr_level"], "C1")
        self.assertEqual(out["status"], "confirmed")
        self.assertTrue(out["complete"])
        for name, row_ in out["skills"].items():
            if name == "speaking":
                self.assertIsNone(row_["level"], "speaking is practice only")
                continue
            self.assertEqual(row_["level"], "C1", name)

    # -------------------------------------------------------- disagreement

    def test_a_model_level_that_disagrees_is_recorded_not_applied(self):
        fake = FakeProvider('{"lvl":"B2","w":{"listening":"fast speech"},"s":{}}')
        out = sitting.submit(OWNER + "conflict", body(at="2026-12-06T10:12:00.000Z"),
                             client=fake)
        self.assertEqual(out["overall_cefr_level"], "B1")
        self.assertEqual(out["disagreement"]["engine"], "B1")
        self.assertEqual(out["disagreement"]["model"], "B2")
        self.assertEqual(out["disagreement"]["resolution"], "engine_kept")
        self.assertEqual(row(OWNER + "conflict")["agreement"], 0)

    def test_an_unreadable_answer_leaves_the_engine_result(self):
        fake = FakeProvider("I cannot help with that.")
        out = sitting.submit(OWNER + "bad", body(at="2026-12-06T10:13:00.000Z"), client=fake)
        self.assertEqual(out["overall_cefr_level"], "B1")
        self.assertIsNone(out["model"]["notes"])
        self.assertEqual(out["model"]["reason"], "invalid_model_output")
        self.assertTrue(out["strengths"], "the engine's own strengths still stand")
        self.assertTrue(row(OWNER + "bad")["level"])

    def test_notes_about_an_unmeasured_skill_are_dropped(self):
        fake = FakeProvider('{"w":{"speaking":"accent","grammar":"articles"},"s":{}}')
        out = sitting.submit(OWNER + "untested", body(at="2026-12-06T10:14:00.000Z"),
                             client=fake)
        self.assertEqual(list(out["model"]["notes"]["weaknesses"]), ["grammar"])
        self.assertIsNone(out["skills"]["speaking"]["level"])
        self.assertIn("text cannot establish", out["skills_not_evaluated"]["speaking"])

    # ------------------------------------------------- insufficient evidence

    def test_two_answers_are_not_a_level(self):
        fake = FakeProvider('{"lvl":"B1"}')
        few = dict(list(answers(("A1",)).items())[:2])
        out = sitting.submit(OWNER + "thin", {"result": {"at": "2026-12-06T10:15:00.000Z",
                                                         "overall": "B1"},
                                              "answers": few}, client=fake)
        self.assertEqual(out["status"], "insufficient")
        self.assertIsNone(out["overall_cefr_level"])
        self.assertEqual(out["model"]["reason"], "insufficient_evidence")
        self.assertEqual(fake.calls, 0, "nothing is asked of the model without evidence")
        self.assertIsNone(out["plan"])
        self.assertIsNone(row(OWNER + "thin")["level"])
        self.assertEqual(row(OWNER + "thin")["status"], "insufficient")

    def test_an_empty_submission_is_refused(self):
        with self.assertRaises(ApiError):
            sitting.submit(OWNER + "empty", {"result": {"at": AT}, "answers": {}},
                           client=FakeProvider('{}'))

    def test_kids_are_not_evaluated_here(self):
        with self.assertRaises(ApiError):
            sitting.submit(OWNER + "kid", body(), audience="kids",
                           client=FakeProvider('{}'))

    # ----------------------------------------------------------- idempotency

    def test_the_same_sitting_is_stored_once_and_reused(self):
        fake = FakeProvider('{"lvl":"B1","w":{"grammar":"articles"},"s":{}}')
        first = sitting.submit(OWNER + "once", body(at="2026-12-06T10:16:00.000Z"),
                               client=fake)
        calls = fake.calls
        second = sitting.submit(OWNER + "once", body(at="2026-12-06T10:16:00.000Z"),
                                client=fake)
        self.assertTrue(second["cached"])
        self.assertFalse(first["cached"])
        self.assertEqual(second["evaluation_id"], first["evaluation_id"])
        self.assertEqual(second["overall_cefr_level"], "B1")
        self.assertEqual(fake.calls, calls, "a resubmission makes no new model call")
        with db.db() as conn:
            count = conn.execute(
                "SELECT COUNT(*) AS n FROM assessment_evaluations WHERE owner_key=?",
                (OWNER + "once",)).fetchone()["n"]
        self.assertEqual(count, 1)

    # ------------------------------------------------------------ the plan

    def test_the_plan_belongs_to_the_stored_evaluation(self):
        fake = FakeProvider('{"lvl":"B1","w":{"listening":"connected speech"},"s":{}}')
        out = sitting.submit(OWNER + "plan", body(at="2026-12-06T10:17:00.000Z"),
                             client=fake)
        self.assertIsNotNone(out["plan"])
        self.assertEqual(out["plan"]["assessment_id"], out["assessment_id"])
        self.assertEqual(out["plan"]["level"], "B1")
        self.assertTrue(3 <= len(out["plan"]["sections"]) <= 6)
        self.assertIn(out["plan_source"], ("deepseek", "deterministic"))
        self.assertIn(out["plan"]["source"], ("assessment", "deepseek"))

    def test_evidence_that_does_not_exist_is_ignored(self):
        clean = sitting.submit(OWNER + "clean", body(at="2026-12-06T10:18:00.000Z"),
                               client=FakeProvider('{}'))
        payload = body(at="2026-12-06T10:18:00.000Z")
        payload["answers"]["ghost-item"] = "x"
        payload["answers"]["w-a1-1"] = {"nope": True}
        payload["writing"] = {"ghost-writing": "text"}
        noisy = sitting.submit(OWNER + "clean", payload, client=FakeProvider('{}'))
        self.assertEqual(noisy["overall_cefr_level"], clean["overall_cefr_level"])
        self.assertEqual(noisy["assessment_id"], clean["assessment_id"])

    # ------------------------------------------------------- the evidence

    def test_the_evidence_report_is_built_from_the_answers(self):
        payload = body(at="2026-12-06T10:19:00.000Z", with_writing=True)
        out = sitting.submit(OWNER + "proof", payload,
                             client=FakeProvider('{"lvl":"B1","w":{"grammar":"tense choice"},"s":{}}'))
        proof = out["evidence"]
        self.assertTrue(proof["tasks"])
        self.assertLessEqual(len(proof["tasks"]), sitting.EVIDENCE_MAX + 5)
        self.assertIn("wrong", [t["mark"] for t in proof["tasks"]])
        sent = []
        for value in payload["answers"].values():
            sent.append(" ".join(str(x) for x in value) if isinstance(value, list) else str(value))
        for text in payload["writing"].values():
            sent.append(str(text))
        for item in engine.bank()["items"]:
            for option in item.get("options") or []:
                sent.append(str(option if not isinstance(option, dict)
                                else option.get("text") or ""))
        for task in proof["tasks"]:
            if task["answer"]:
                self.assertTrue(any(task["answer"][:16] in text for text in sent), task)
        writing = [t for t in proof["tasks"] if t["skill"] == "writing"]
        self.assertTrue(writing, "the written tasks appear in their own report")
        self.assertIn("rubric points", writing[0]["detail"])
        self.assertTrue(any("speaking" in line.lower() for line in proof["limits"]))
        self.assertIn("no model call", proof["note"])

    def test_a_selected_answer_is_reported_in_words_not_as_an_index(self):
        item = next(i for i in engine.bank()["items"]
                    if i.get("kind") == "mcq" and len(i.get("options") or []) >= 3)
        wrong = (int(item["answer"]) + 1) % len(item["options"])
        row = sitting._evidence_row(item, item["band"], wrong)
        self.assertEqual(row["answer"], str(item["options"][wrong]))
        self.assertEqual(row["mark"], "wrong")

    def test_the_model_notes_are_not_the_evidence_report(self):
        out = sitting.submit(OWNER + "proof-split", body(at="2026-12-06T10:20:00.000Z"),
                             client=FakeProvider('{"lvl":"B1","w":{"grammar":"tense choice"},"s":{}}'))
        self.assertEqual(out["skills"]["grammar"]["weaknesses"], ["tense choice"])
        for task in out["evidence"]["tasks"]:
            self.assertNotIn("tense choice", task.get("prompt") or "")
            self.assertNotIn("tense choice", task.get("detail") or "")
        self.assertTrue(any("not an examiner report" in line
                            for line in out["evidence"]["limits"]))

    def test_unanswered_skills_have_no_evidence_rows(self):
        out = sitting.submit(OWNER + "proof-empty",
                             body(at="2026-12-06T10:21:00.000Z"), client=FakeProvider('{}'))
        self.assertFalse([t for t in out["evidence"]["tasks"] if t["skill"] == "writing"])
        self.assertTrue(any("No writing" in line for line in out["evidence"]["limits"]))

    def test_a_stored_evaluation_returns_the_same_evidence(self):
        payload = body(at="2026-12-06T10:22:00.000Z")
        first = sitting.submit(OWNER + "proof-store", payload, client=FakeProvider('{}'))
        again = sitting.submit(OWNER + "proof-store", payload, client=FakeProvider('{}'))
        self.assertTrue(again["cached"])
        self.assertEqual(again["evidence"], first["evidence"])

    # ------------------------------------------------------------- the budget

    def test_the_sitting_request_fits_the_interaction_budget(self):
        state, used = sitting._state(answers(("A1", "A2", "B1")), writing())
        self.assertGreater(used, 0)
        summary = engine.summary(state)
        messages = prompts.sitting_messages(sitting._payload(summary, state))
        self.assertEqual(messages[0]["content"], prompts.SITTING)
        estimate = token_budget.estimate_messages(messages)
        self.assertLessEqual(estimate, token_budget.PREFLIGHT_INPUT_CEILING)
        self.assertLessEqual(prompts.MAX_OUTPUT["sitting"], 300)


if __name__ == "__main__":
    unittest.main()
