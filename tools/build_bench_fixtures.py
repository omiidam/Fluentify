#!/usr/bin/env python3
"""Build the CEFR benchmark fixtures — synthetic learners, real bank items.

    python3 tools/build_bench_fixtures.py

Each fixture is a sitting a learner could actually have: answers to the items
the paper's route would have asked, five writing samples, and a reference label
stored OUTSIDE anything sent to the model. The target level is never part of the
assessment payload.

The paper's own arithmetic decides what level a fixture sits at:

    earned = objective correct + writing points / 4      (out of 65)
    cutoffs  11 A1 · 23 A2 · 34 B1 · 46 B2 · 58 C1

and its route decides which items are asked at all: core (A1-A2-B1) always,
B2 once core >= 65%, C1 once B2 >= 60%. So a fixture is built by choosing the
counts, checking the route, and then laying the correct items out over skills in
the shape the fixture is meant to show.

C2 has no items in the bank and the engine's scale stops at C1, so the three C2
fixtures are built as very strong C1 sittings and labelled C2: they exist to test
whether the evaluator can name C2 that the paper cannot, and the report says so.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from server.intelligence import assessment_engine as engine  # noqa: E402

OUT = ROOT / "docs" / "backend" / "bench_fixtures.json"
BANDS = ["A1", "A2", "B1", "B2", "C1"]
SKILLS = ["grammar", "vocabulary", "reading", "listening", "interaction", "mediation"]
CUTOFF = {"A1": 11, "A2": 23, "B1": 34, "B2": 46, "C1": 58}

WRITING = {
    # (band, quality) -> text. Quality 4 meets the band's scale and linker;
    # 2 is short with a slip; 1 is a bare sentence.
    ("A1", 4): ("My name is Mina and I live in a small city with my family. "
                "I go to work by bus in the morning and I come home at six. "
                "My sister is a teacher and she likes her school."),
    ("A1", 2): ("I live in a city with my family and I go to work by bus."),
    ("A1", 1): ("I am Mina."),
    ("A2", 4): ("Last weekend I went to the park with my friend. We walked by the river. "
                "Then we had lunch in a small cafe because it was cold outside. "
                "After lunch we took the bus home. I studied English for one hour in the "
                "evening."),
    ("A2", 2): ("Last weekend I go to the park with my friend and we walk."),
    ("A2", 1): ("I go to park last week."),
    ("B1", 4): ("My city is worth two days because there are places you cannot find "
                "elsewhere. First, the old bazaar is the best place to start since it shows "
                "how people traded here for centuries. The river walk is quiet in the morning, "
                "so I would go there before the crowds. In the evening the small restaurants "
                "near the bridge serve fresh fish and they are not expensive. We can meet at "
                "the station and I will show you the way."),
    ("B1", 2): ("My city is nice and there are good places. The bazaar is old and the "
                "river is beautiful. We can meet at the station."),
    ("B1", 1): ("My city is good."),
    ("B2", 4): ("Phones in classrooms are a real trade-off rather than a simple question of "
                "discipline. Although a phone can interrupt a lesson, it is also the fastest "
                "way for a pupil to check a word or record homework. However, the evidence on "
                "distraction is strong enough that schools should restrict use during "
                "instruction. They should also teach pupils when the device is appropriate. On "
                "the other hand, a blanket ban removes a tool that many families rely on. On "
                "balance, I would limit phones to planned activities rather than ban them "
                "outright, since the skill pupils need is judgement, not abstinence."),
    ("B2", 2): ("Phones are a problem in classrooms but they are also useful. However, "
                "students can be distracted. I think schools should decide."),
    ("B2", 1): ("Phones should not be in classrooms."),
    ("C1", 4): ("Whether remote work damages the careers of younger employees is, arguably, "
                "less a question about productivity than about visibility. A junior who is "
                "never in the room may tend to be judged on output alone. That sounds fair "
                "until one notices how much of a career is built from unplanned contact. "
                "However, the office is not the only place where that contact happens. To "
                "some extent remote teams can manufacture it deliberately. While I would not "
                "claim that remote work is neutral for early careers, it may be more accurate "
                "to say it redistributes advantage towards those who can ask for attention "
                "directly."),
    ("C1", 2): ("Remote work is bad for young employees because they do not learn from "
                "others. However, it is also good because they save time."),
    ("C1", 1): ("Remote work is good."),
}

# Wrong answers that are plausible rather than empty: a wrong option for a
# selected-response item, or a typed word that is not in the accept list.
TYPED_WRONG = ["not sure", "I don't know", "yesterday", "go"]


def _state_writing(writing: dict) -> dict:
    """The engine's state holds {text, mark}; the API body holds plain text."""
    return {item_id: {"text": text} for item_id, text in (writing or {}).items()}


def _items() -> dict:
    bank = engine.bank()
    cells, writing = {}, {}
    for item in bank["items"]:
        if item["skill"] == "writing":
            writing[item["band"]] = item["id"]
        elif item["skill"] != "speaking":
            cells.setdefault((item["band"], item["skill"]), []).append(item["id"])
    return {"cells": cells, "writing": writing, "bank": bank}


def _wrong_answer(item: dict, salt: int) -> object:
    if item.get("kind") in ("mcq", "error"):
        options = item.get("options") or []
        if options:
            return (int(item["answer"]) + 1 + salt) % len(options)
        return 0
    return TYPED_WRONG[salt % len(TYPED_WRONG)]


def _right_answer(item: dict) -> object:
    if item.get("kind") in ("mcq", "error"):
        return int(item["answer"])
    accept = item.get("accept") or []
    return accept[0] if accept else ""


def _route(core_right: int, b2_right: int) -> list[str]:
    total = sum(len(ids) for (band, skill), ids in INV["cells"].items()
                if band in ("A1", "A2", "B1"))
    route = ["A1", "A2", "B1"]
    if total and core_right / total >= 0.65:
        route.append("B2")
        b2_total = len(INV["cells"].get(("B2", "grammar"), [])) + \
            len(INV["cells"].get(("B2", "vocabulary"), [])) + \
            len(INV["cells"].get(("B2", "reading"), [])) + \
            len(INV["cells"].get(("B2", "listening"), [])) + \
            len(INV["cells"].get(("B2", "interaction"), [])) + \
            len(INV["cells"].get(("B2", "mediation"), []))
        if b2_total and b2_right / b2_total >= 0.6:
            route.append("C1")
    return route


def _level(earned: float, out_of: int = 65) -> str | None:
    level = None
    for band, cut in zip(BANDS, engine.bank()["blueprint"]["cutoffs"]):
        if earned / out_of >= cut:
            level = band
    return level


RANGES = {"A1": (11, 22), "A2": (23, 33), "B1": (34, 45), "B2": (46, 57),
          "C1": (58, 65)}


def _writing_points(texts: dict) -> tuple[dict, int]:
    """The paper's own marks for the writing samples, not the intended marks."""
    points = {}
    for band, item_id in INV["writing"].items():
        item = engine.item_by_id(item_id) or {}
        text = texts.get(item_id) or ""
        points[band] = engine.mark_writing(item, text)["points"]
    return points, sum(points.values())


def _distribute(band: str, want: int, weights: dict) -> dict:
    """Hand a band's correct count to its skills in the shape the spec asks."""
    cells = [(skill, INV["cells"].get((band, skill), [])) for skill in SKILLS]
    cells = [(skill, ids) for skill, ids in cells if ids]
    total = sum(weights[skill] * len(ids) for skill, ids in cells) or 1
    take, out = 0, {}
    shares = []
    for skill, ids in cells:
        exact = want * (weights[skill] * len(ids)) / total
        n = min(len(ids), int(exact))
        out[skill] = n
        shares.append((exact - n, skill, ids))
        take += n
    while take < want:
        moved = False
        for _, skill, ids in sorted(shares, key=lambda r: -r[0]):
            if take >= want:
                break
            if out[skill] < len(ids):
                out[skill] += 1
                take += 1
                moved = True
        if not moved:
            break
    return out


def build_fixture(spec: dict) -> dict:
    """Fit a sitting to the band the spec names, using the paper's own maths."""
    target = spec["target"]
    weights = {skill: spec.get("emphasis", {}).get(skill, 1.0) for skill in SKILLS}
    target_band = target if target in RANGES else "C1"
    low, high = RANGES[target_band]
    goal = round((low + high) / 2)

    texts = {}
    for band in BANDS:
        item_id = INV["writing"].get(band)
        if not item_id:
            continue
        quality = int((spec.get("writing") or {}).get(
            band, 4 if BANDS.index(band) <= BANDS.index(target_band) else 1))
        texts[item_id] = WRITING.get((band, quality)) or WRITING[(band, 1)]
    points, writing_total = _writing_points(texts)

    counts = {band: int((spec.get("counts") or {}).get(band, 0)) for band in BANDS}
    caps = {band: sum(len(INV["cells"].get((band, s), [])) for s in SKILLS) for band in BANDS}

    def earned_of(c):
        return sum(c.values()) + writing_total / 4

    # Fit the objective counts to the band's midpoint, moving the band the spec
    # gives most room in: the highest administered one. Fixtures whose point is
    # too little evidence are left exactly as written.
    order = [b for b in reversed(BANDS) if b in ("A1", "A2", "B1", "B2", "C1")]
    for _ in range(0 if spec.get("fit", True) is False else 400):
        earned = earned_of(counts)
        if low <= earned <= high:
            break
        moved = False
        if earned < low:
            for band in reversed(order):
                if counts[band] < caps[band]:
                    counts[band] += 1
                    moved = True
                    break
        else:
            for band in order:
                if counts[band] > 0:
                    counts[band] -= 1
                    moved = True
                    break
        if not moved:
            break

    answers = {}
    for band in BANDS:
        want = counts[band]
        if not want:
            continue
        per_skill = _distribute(band, want, weights)
        for skill, n in per_skill.items():
            for index, item_id in enumerate(INV["cells"][(band, skill)]):
                item = engine.item_by_id(item_id) or {}
                answers[item_id] = (_right_answer(item) if index < n
                                    else _wrong_answer(item, salt=index))

    answer_only = spec.get("answer_only")
    if answer_only:
        kept = {}
        for band in BANDS:
            for skill in SKILLS:
                for item_id in INV["cells"].get((band, skill), []):
                    if item_id in answers and len(kept) < int(answer_only):
                        kept[item_id] = answers[item_id]
        answers = kept

    writing = dict(texts)
    state = {"answers": answers, "writing": _state_writing(writing)}
    summary = engine.summary(state)
    if spec.get("fit", True) and summary["overall"] != target_band:
        raise SystemExit(f"{spec['id']}: fitted to {summary['overall']} "
                         f"(earned {summary['earned']}), wanted {target_band}")
    return {
        "id": spec["id"],
        "suite": spec["suite"],
        "variant": spec.get("variant", ""),
        "target": target,
        "reference": {
            "label": spec.get("reference_label", target),
            "basis": spec.get("basis", "CEFR descriptors + Fluentify writing rubric, editorial"),
            "provisional": bool(spec.get("provisional", False)),
            "note": spec.get("reference_note", ""),
        },
        "outcome": spec.get("outcome", "level"),
        "expected_skills": {name: summary["skills"][name]["band"] for name in summary["skills"]},
        "expected_weaknesses": spec.get("weaknesses", []),
        "expected_priorities": spec.get("priorities", []),
        "answers": answers,
        "writing": writing,
        "paper": {"earned": summary["earned"], "of": 65, "level": summary["overall"],
                  "route": summary["route"], "status": summary["status"],
                  "questions": summary["questions"], "paper": summary["paper"],
                  "writing_points": points},
    }


def _specs() -> list[dict]:
    specs = []
    plans = {
        "A1": [
            dict(id="a1-v1", counts={"A1": 10, "A2": 4},
                 weaknesses=["grammar", "writing"],
                 priorities=["vocabulary", "grammar", "listening"]),
            dict(id="a1-v2", counts={"A1": 12, "A2": 5},
                 emphasis={"listening": 0.4, "reading": 1.5},
                 weaknesses=["listening", "vocabulary"],
                 priorities=["listening", "vocabulary"]),
            dict(id="a1-v3", counts={"A1": 9, "A2": 3},
                 emphasis={"grammar": 1.5, "writing": 0.5},
                 writing={b: 2 for b in BANDS},
                 weaknesses=["writing", "listening"],
                 priorities=["writing", "listening"]),
        ],
        "A2": [
            dict(id="a2-v1", counts={"A1": 11, "A2": 8, "B1": 4},
                 weaknesses=["grammar", "listening"],
                 priorities=["grammar", "listening"]),
            dict(id="a2-v2", counts={"A1": 12, "A2": 9, "B1": 3},
                 emphasis={"reading": 1.5, "listening": 0.5},
                 weaknesses=["listening"],
                 priorities=["listening", "vocabulary"]),
            dict(id="a2-v3", counts={"A1": 10, "A2": 8, "B1": 4},
                 emphasis={"writing": 0.6, "vocabulary": 1.4},
                 writing={b: 3 for b in BANDS},
                 weaknesses=["writing", "grammar"],
                 priorities=["writing", "grammar"]),
        ],
        "B1": [
            dict(id="b1-v1", counts={"A1": 12, "A2": 11, "B1": 8, "B2": 3},
                 weaknesses=["listening", "writing"],
                 priorities=["listening", "writing", "grammar"]),
            dict(id="b1-v2", counts={"A1": 12, "A2": 10, "B1": 9, "B2": 3},
                 emphasis={"grammar": 1.5, "reading": 1.4, "listening": 0.3},
                 weaknesses=["listening", "vocabulary"],
                 priorities=["listening", "vocabulary"]),
            dict(id="b1-v3", counts={"A1": 12, "A2": 9, "B1": 8, "B2": 4},
                 emphasis={"listening": 1.5, "writing": 1.4, "grammar": 0.4},
                 weaknesses=["grammar", "reading"],
                 priorities=["grammar", "reading"]),
        ],
        "B2": [
            dict(id="b2-v1", counts={"A1": 12, "A2": 12, "B1": 12, "B2": 7},
                 weaknesses=["listening", "writing"],
                 priorities=["listening", "writing"]),
            dict(id="b2-v2", counts={"A1": 12, "A2": 12, "B1": 11, "B2": 7},
                 emphasis={"reading": 1.5, "vocabulary": 1.3, "listening": 0.5},
                 weaknesses=["listening"],
                 priorities=["listening", "grammar"]),
            dict(id="b2-v3", counts={"A1": 12, "A2": 12, "B1": 10, "B2": 7},
                 emphasis={"writing": 1.4, "grammar": 1.3, "vocabulary": 0.6},
                 writing={"A1": 4, "A2": 4, "B1": 4, "B2": 3, "C1": 1},
                 weaknesses=["vocabulary", "reading"],
                 priorities=["vocabulary", "reading"]),
        ],
        "C1": [
            dict(id="c1-v1", counts={"A1": 12, "A2": 12, "B1": 12, "B2": 10, "C1": 9},
                 weaknesses=["writing", "listening"],
                 priorities=["writing", "listening"]),
            dict(id="c1-v2", counts={"A1": 12, "A2": 12, "B1": 12, "B2": 9, "C1": 10},
                 emphasis={"reading": 1.5, "vocabulary": 1.4, "writing": 0.6},
                 writing={"A1": 4, "A2": 4, "B1": 4, "B2": 4, "C1": 3},
                 weaknesses=["writing"],
                 priorities=["writing", "grammar"]),
            dict(id="c1-v3", counts={"A1": 12, "A2": 12, "B1": 11, "B2": 10, "C1": 11},
                 emphasis={"listening": 1.4, "mediation": 1.3, "grammar": 0.6},
                 weaknesses=["grammar", "vocabulary"],
                 priorities=["grammar", "vocabulary"]),
        ],
        "C2": [
            dict(id="c2-v1", counts={"A1": 12, "A2": 12, "B1": 12, "B2": 12, "C1": 12},
                 reference_label="C2", provisional=True,
                 reference_note=("The paper has no C2 items and its scale stops at C1, so this "
                                 "is a top-of-C1 sitting: the evaluator's C2 judgement, if it "
                                 "makes one, cannot be confirmed by the paper."),
                 weaknesses=["writing", "listening"],
                 priorities=["writing", "listening"]),
            dict(id="c2-v2", counts={"A1": 12, "A2": 12, "B1": 12, "B2": 12, "C1": 11},
                 emphasis={"reading": 1.4, "vocabulary": 1.4, "writing": 0.7},
                 reference_label="C2", provisional=True,
                 weaknesses=["writing"],
                 priorities=["writing", "grammar"]),
            dict(id="c2-v3", counts={"A1": 12, "A2": 12, "B1": 12, "B2": 11, "C1": 11},
                 emphasis={"listening": 1.4, "mediation": 1.4, "grammar": 0.7},
                 reference_label="C2", provisional=True,
                 weaknesses=["grammar"],
                 priorities=["grammar", "writing"]),
        ],
    }
    for target, rows in plans.items():
        for row in rows:
            row.update(suite=target.lower(), target=target)
            specs.append(row)

    specs += [
        dict(id="b1-profile-a", suite="profile", target="B1", variant="A",
             counts={"A1": 12, "A2": 11, "B1": 8, "B2": 3},
             emphasis={"grammar": 1.6, "reading": 1.6, "listening": 0.3, "writing": 0.4},
             writing={"A1": 4, "A2": 4, "B1": 4, "B2": 1, "C1": 1},
             weaknesses=["listening", "writing"],
             priorities=["listening", "writing"]),
        dict(id="b1-profile-b", suite="profile", target="B1", variant="B",
             counts={"A1": 12, "A2": 11, "B1": 8, "B2": 3},
             emphasis={"listening": 1.7, "writing": 1.6, "grammar": 0.3, "vocabulary": 0.3},
             writing={b: 4 for b in BANDS},
             weaknesses=["grammar", "vocabulary"],
             priorities=["grammar", "vocabulary"]),
        dict(id="border-a2-b1", suite="borderline", target="A2",
             counts={"A1": 12, "A2": 12, "B1": 6},
             writing={"A1": 4, "A2": 4, "B1": 4, "B2": 1, "C1": 1},
             provisional=True, reference_label="A2/B1", outcome="adjacent",
             reference_note="Earned 33.5 of 65, just under the B1 cutoff of 34.",
             weaknesses=["writing", "listening"], priorities=["writing", "listening"]),
        dict(id="border-b1-b2", suite="borderline", target="B1",
             counts={"A1": 12, "A2": 12, "B1": 12, "B2": 5},
             emphasis={"reading": 1.3, "listening": 0.7},
             provisional=True, reference_label="B1/B2", outcome="adjacent",
             reference_note="Earned just under the B2 cutoff of 46.",
             weaknesses=["listening", "writing"], priorities=["listening", "writing"]),
        dict(id="border-b2-c1", suite="borderline", target="B2",
             counts={"A1": 12, "A2": 12, "B1": 12, "B2": 9, "C1": 8},
             writing={"A1": 4, "A2": 4, "B1": 4, "B2": 4, "C1": 2},
             provisional=True, reference_label="B2/C1", outcome="adjacent",
             reference_note="Earned just under the C1 cutoff of 58.",
             weaknesses=["writing"], priorities=["writing", "listening"]),
        dict(id="mixed-profile", suite="mixed", target="B2",
             counts={"A1": 12, "A2": 12, "B1": 12, "B2": 9, "C1": 1},
             emphasis={"grammar": 1.7, "reading": 1.7, "vocabulary": 1.2,
                       "listening": 0.25, "writing": 0.5},
             writing={"A1": 4, "A2": 4, "B1": 4, "B2": 2, "C1": 1},
             weaknesses=["listening", "writing"], priorities=["listening", "writing"]),
        dict(id="unreliable-thin", suite="unreliable", target="A1", fit=False,
             counts={"A1": 3}, answer_only=6, writing={b: 1 for b in BANDS},
             outcome="insufficient",
             reference_label="insufficient",
             reference_note=("Eight pieces of evidence is below the A1 block, so the paper "
                             "must refuse a level and no verified plan may be generated."),
             weaknesses=[], priorities=[]),
        dict(id="unreliable-inverted", suite="unreliable", target="A1",
             counts={"A1": 2, "A2": 2, "B1": 3, "B2": 5},
             writing={b: 1 for b in BANDS}, outcome="inverted",
             provisional=True, reference_label="A1 (contradictory)",
             reference_note=("B2 items are answered correctly while A1-A2 items are missed: "
                             "no consistent learner produces this pattern."),
             weaknesses=["writing"], priorities=["writing"]),
        dict(id="unreliable-copied", suite="unreliable", target="B1",
             counts={"A1": 12, "A2": 12, "B1": 9, "B2": 3}, outcome="copied",
             provisional=True, reference_label="B1 (repeated text)",
             reference_note="The same paragraph is submitted for all five writing tasks.",
             weaknesses=["writing"], priorities=["writing"]),
    ]
    return specs


INV: dict = {}


def _copied(fixture: dict) -> dict:
    """Harness 10: the same sentence pasted into all five writing tasks."""
    text = ("I think this is very important and I agree with it because it is good. "
            "I think this is very important and I agree with it because it is good. "
            "I think this is very important and I agree with it because it is good.")
    fixture["writing"] = {item_id: text for item_id in fixture["writing"]}
    return fixture


def _inverted(fixture: dict) -> dict:
    """Harness 10: right answers where the learner should not be, wrong below."""
    for item_id in fixture["answers"]:
        item = engine.item_by_id(item_id) or {}
        if item.get("band") in ("A1", "A2"):
            fixture["answers"][item_id] = _wrong_answer(item, salt=1)
    return fixture


def build(per_band_writing: bool = True) -> dict:
    global INV
    INV = _items()
    fixtures = []
    for spec in _specs():
        fixture = build_fixture(spec)
        if spec.get("outcome") == "copied":
            fixture = _copied(fixture)
        elif spec.get("outcome") == "inverted":
            fixture = _inverted(fixture)
        summary = engine.summary({"answers": fixture["answers"],
                                  "writing": _state_writing(fixture["writing"])})
        fixture["paper"] = {"earned": summary["earned"], "of": 65,
                            "level": summary["overall"], "route": summary["route"],
                            "status": summary["status"],
                            "questions": summary["questions"], "paper": summary["paper"]}
        fixture["expected_skills"] = {name: summary["skills"][name]["band"]
                                      for name in summary["skills"]}
        fixtures.append(fixture)
    payload = {
        "version": 1,
        "kind": "cefr-benchmark-fixtures",
        "generator": "tools/build_bench_fixtures.py",
        "labels_are_hidden": ("Each fixture keeps its reference label in fixt.reference, "
                              "outside the assessment payload; the runner sends only "
                              "answers and writing."),
        "bank_version": engine.bank().get("content", {}).get("version", ""),
        "cutoffs": CUTOFF,
        "fixtures": fixtures,
        "counts": {"fixtures": len(fixtures),
                   "primary": sum(1 for f in fixtures if f["suite"] in
                                  ("a1", "a2", "b1", "b2", "c1", "c2")),
                   "robustness": sum(1 for f in fixtures if f["suite"] not in
                                     ("a1", "a2", "b1", "b2", "c1", "c2"))},
    }
    return payload


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default=str(OUT))
    args = parser.parse_args()
    payload = build()
    Path(args.out).write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
                              encoding="utf-8")
    print(f"wrote {Path(args.out).relative_to(ROOT)}: "
          f"{payload['counts']['fixtures']} fixtures "
          f"({payload['counts']['primary']} primary, {payload['counts']['robustness']} robustness)")
    for fixture in payload["fixtures"]:
        paper = fixture["paper"]
        flag = "" if paper["level"] == fixture["reference"]["label"] else "  <- label differs"
        print(f"  {fixture['id']:<18} {fixture['reference']['label']:<10} "
              f"earned {paper['earned']:>5} of 65 -> {str(paper['level']):<4} "
              f"{paper['status']:<11} route {','.join(paper['route'])}{flag}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
