"""Deterministic assessment engine reused from Fluentify's level test.

The browser engine remains authoritative for the learner-facing paper. This
module mirrors its approved rules on the server so adaptive sessions can be
scored, resumed on another device and reported without a model call:

* the A1-C1 blueprint and cutoffs,
* the core-first route that only opens B2/C1 on strong evidence,
* exact answer keys for objective items,
* the four-point writing rubric (length, sentences, link, slips),
* full-bank denominators so a short route cannot claim a higher band.

DeepSeek is not used here. It only receives productive responses through
assessment.py when linguistic interpretation is genuinely needed.
"""

from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

from .. import config
from ..auth import ApiError

BANDS = ["A1", "A2", "B1", "B2", "C1"]
PRE = "Pre-A1"
TYPED = {"cloze", "transform", "order"}

SLIPS = [
    (r"\b(he|she|it)\s+don'?t\b", "he/she/it with don't"),
    (r"\b(i|you|we|they)\s+doesn'?t\b", "doesn't after a plural subject"),
    (r"\b(i|you|we|they)\s+(is|was)\b", "is/was after a plural subject"),
    (r"\b(he|she|it)\s+(are|were)\b", "are/were after a singular subject"),
    (r"\ba\s+(?!(user|university|useful|usual|one|euro))[aeiou]\w*", "a before a vowel"),
    (r"\ban\s+(?!(hour|honest|honor|heir))[^aeiou\s]\w*", "an before a consonant"),
    (r"\bmore\s+\w+er\b", "double comparative"),
    (r"\bmost\s+\w+est\b", "double superlative"),
]


@lru_cache(maxsize=1)
def bank() -> dict:
    path = Path(config.ROOT / "level_test.json")
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ApiError(503, "assessment_unavailable", "The level-test bank is unavailable.") from exc


def item_by_id(item_id: str) -> dict | None:
    return next((i for i in bank().get("items", []) if i.get("id") == item_id), None)


def normalize(value) -> str:
    text = str(value if value is not None else "")
    text = text.replace("\u2019", "'").replace("`", "'")
    text = re.sub(r"\s+", " ", text).strip().lower()
    return re.sub(r"[.!?]+$", "", text)


def is_correct(item: dict, value) -> bool:
    if item.get("kind") in ("mcq", "error"):
        try:
            return int(value) == int(item.get("answer"))
        except (TypeError, ValueError):
            return False
    if item.get("kind") not in TYPED:
        return False
    if value in (None, ""):
        return False
    given = " ".join(value) if isinstance(value, list) else value
    return normalize(given) in {normalize(a) for a in item.get("accept", [])}


def writing_slips(text: str) -> list[str]:
    body = str(text or "").strip()
    if not body:
        return ["nothing written yet"]
    slips = []
    if re.match(r"^[a-z]", body):
        slips.append("the first word is not capitalised")
    if not re.search(r"[.!?]\s*$", body):
        slips.append("no full stop at the end")
    if re.search(r"(^|\s)i(\s|$|[,.])", body):
        slips.append('"i" in lower case')
    if re.search(r" {2,}", body):
        slips.append("double spaces")
    if re.search(r"\s+[,.!?;:]", body):
        slips.append("a space before punctuation")
    for pattern, label in SLIPS:
        if re.search(pattern, body, re.I):
            slips.append(label)
    return slips


def mark_writing(item: dict, text: str) -> dict:
    scale = (bank().get("writingScale") or {}).get(item.get("band"), {})
    words_target = int(scale.get("words") or 30)
    sentences_target = int(scale.get("sentences") or 3)
    body = str(text or "")
    words = len(re.findall(r"[A-Za-z][A-Za-z'\u2019-]*", body))
    sentences = len([p for p in re.split(r"[.!?]+", body) if p.strip()])
    lower = " " + body.lower().replace("\u2019", "'") + " "
    needs = item.get("needs") or []
    linked = [n for n in needs if n in lower]
    slips = writing_slips(text)
    parts = [
        {"id": "length", "ok": words >= words_target,
         "note": f"{words}/{words_target} words"},
        {"id": "sentences", "ok": sentences >= sentences_target,
         "note": f"{sentences}/{sentences_target} sentences"},
        {"id": "link", "ok": bool(linked),
         "note": f'found "{linked[0]}"' if linked
         else f"wanted {' / '.join(needs[:2]) or 'a link'}"},
        {"id": "accuracy", "ok": words > 0 and len(slips) <= 1,
         "note": (slips[0] if slips else "no slips found") if words else "nothing to check"},
    ]
    return {"points": sum(1 for p in parts if p["ok"]), "total": 4,
            "parts": parts, "words": words, "sentences": sentences, "slips": slips}


def band_ids(band: str, objective_only: bool = True) -> list[str]:
    objective = set(bank()["blueprint"].get("objective") or [])
    return [i["id"] for i in bank().get("items", [])
            if i.get("band") == band and (not objective_only or i.get("skill") in objective)]


def _band_tally(answers: dict, band: str) -> dict:
    ids = band_ids(band)
    right = sum(1 for item_id in ids
                if is_correct(item_by_id(item_id) or {}, answers.get(item_id)))
    return {"right": right, "total": len(ids), "share": right / len(ids) if ids else 0.0}


def route(answers: dict) -> list[str]:
    bp = bank()["blueprint"]
    core = list(bp.get("core") or BANDS[:3])
    upper = list(bp.get("upper") or BANDS[3:])
    right = sum(_band_tally(answers, b)["right"] for b in core)
    total = sum(_band_tally(answers, b)["total"] for b in core)
    if total and right / total >= 0.65 and upper:
        core.append(upper[0])
        if _band_tally(answers, upper[0])["share"] >= 0.6 and len(upper) > 1:
            core.append(upper[1])
    return core


def expected_ids(answers: dict) -> list[str]:
    return [item_id for band in route(answers) for item_id in band_ids(band)]


def has_answer(value) -> bool:
    return value not in (None, "") and (not isinstance(value, (list, dict)) or len(value) > 0)


def public_item(item: dict) -> dict:
    safe = {k: item.get(k) for k in ("id", "skill", "band", "subskill", "kind",
                                     "difficulty", "ability", "prompt", "options",
                                     "needs", "tokens", "weight", "domain", "taskType")}
    if item.get("passage"):
        passage = next((p for p in bank().get("passages", [])
                        if p.get("id") == item["passage"]), None)
        safe["passage"] = passage
    elif item.get("text"):
        safe["text"] = item["text"]
    safe["item_version"] = item.get("itemVersion", "")
    return {k: v for k, v in safe.items() if v is not None}


def next_item(state: dict) -> dict | None:
    answers = state.get("answers") or {}
    for item_id in expected_ids(answers):
        if not has_answer(answers.get(item_id)):
            item = item_by_id(item_id)
            if item:
                return public_item(item)
    # The approved paper has one writing task per band (five in total), even
    # when the objective route stops after the core. This keeps the existing
    # 41-item core paper and full-bank writing denominator intact.
    writing = state.get("writing") or {}
    for band in BANDS:
        item = next((i for i in bank().get("items", [])
                     if i.get("skill") == "writing" and i.get("band") == band), None)
        if item and not str((writing.get(item["id"]) or {}).get("text") or "").strip():
            return public_item(item)
    return None


def validate_answer(item: dict, answer):
    if item.get("kind") in ("mcq", "error"):
        if isinstance(answer, bool):
            raise ApiError(400, "invalid_answer", "Choose one of the options.")
        if isinstance(answer, int):
            return answer
        if isinstance(answer, str) and answer.strip().isdigit():
            return int(answer)
        raise ApiError(400, "invalid_answer", "Choose one of the options.")
    if item.get("kind") in TYPED:
        if not isinstance(answer, str):
            raise ApiError(400, "invalid_answer", "Type your answer.")
        return answer[:1000]
    if item.get("kind") == "shortwriting":
        if not isinstance(answer, str) or len(answer) > 5000:
            raise ApiError(400, "invalid_answer", "Writing must be text under 5000 characters.")
        return answer
    raise ApiError(400, "unsupported_item", "That item cannot be answered.")


def submit(state: dict, item_id: str, answer) -> dict:
    item = item_by_id(item_id)
    if not item:
        raise ApiError(404, "item_not_found", "No such assessment item.")
    expected = next_item(state)
    if not expected or expected["id"] != item_id:
        raise ApiError(409, "item_not_open", "That is not the next item in the active route.")
    clean = validate_answer(item, answer)
    if item.get("kind") == "shortwriting":
        state.setdefault("writing", {})[item_id] = {
            "text": clean, "mark": mark_writing(item, clean)}
        return {"item": item, "correct": None, "mark": state["writing"][item_id]["mark"]}
    state.setdefault("answers", {})[item_id] = clean
    return {"item": item, "correct": is_correct(item, clean), "mark": None}


def level_from(right: float, total: int) -> str | None:
    if not total:
        return None
    share = right / total
    level = None
    for band, cutoff in zip(BANDS, bank()["blueprint"]["cutoffs"]):
        if share >= cutoff:
            level = band
    return level


def _confidence(right: int, total: int) -> dict:
    p = right / total if total else 0
    se = (p * (1 - p) / total) ** 0.5 if total else 0.5
    near = any(abs(p - c) <= se for c in bank()["blueprint"]["cutoffs"])
    return {"se": round(se, 2), "confidence": "medium" if near else "high",
            "margin": 1 if near else 0}


def summary(state: dict) -> dict:
    answers = state.get("answers") or {}
    writing = state.get("writing") or {}
    b = bank()
    bp = b["blueprint"]
    objective = bp.get("objective") or [s for s in bp.get("assessed", []) if s != "writing"]
    full_bands = len(bp.get("bands") or BANDS)
    skills = {}
    for skill in objective:
        right = 0
        asked = 0
        by_band = {}
        for band in BANDS:
            ids = [i["id"] for i in b["items"]
                   if i.get("skill") == skill and i.get("band") == band]
            band_right = 0
            for item_id in ids:
                if has_answer(answers.get(item_id)):
                    asked += 1
                    if is_correct(item_by_id(item_id) or {}, answers[item_id]):
                        right += 1
                        band_right += 1
            by_band[band] = {"right": band_right, "total": len(ids)}
        total = (bp.get("perBand") or {}).get(skill, 0) * full_bands
        skills[skill] = {
            "right": right, "total": total, "asked": asked,
            "band": level_from(right, total), "bands": by_band,
            # The share is what the planner and the page read to tell two
            # learners at the same band apart; it is measured, not estimated.
            "share": round(right / total * 100) if total else 0,
            **_confidence(right, total),
        }
    writing_marks = []
    writing_right = 0
    writing_texts = 0
    for band in BANDS:
        item = next((i for i in b["items"]
                     if i.get("skill") == "writing" and i.get("band") == band), None)
        if not item:
            continue
        text = str((writing.get(item["id"]) or {}).get("text") or "")
        mark = mark_writing(item, text) if text else {
            "points": 0, "total": 4, "words": 0, "sentences": 0, "slips": []}
        if text.strip():
            writing_texts += 1
        writing_right += mark["points"]
        writing_marks.append({"id": item["id"], "band": band,
                              "answered": bool(text.strip()), "mark": mark})
    writing_total = 4 * len(writing_marks)
    skills["writing"] = {
        "right": writing_right, "total": writing_total, "asked": writing_texts,
        "band": level_from(writing_right, writing_total),
        "scored": "rubric", "marks": writing_marks,
        "share": round(writing_right / writing_total * 100) if writing_total else 0,
        **_confidence(writing_right, writing_total),
    }

    objective_right = sum(skills[s]["right"] for s in objective)
    objective_total = sum(skills[s]["total"] for s in objective)
    per_task = bp.get("writingPoints") or 4
    earned = objective_right + (writing_right / per_task if per_task else 0)
    out_of = objective_total + len(writing_marks)
    sitting = expected_ids(answers)
    answered_objective = sum(1 for item_id in sitting if has_answer(answers.get(item_id)))
    complete = (answered_objective == len(sitting)
                and writing_texts == len(writing_marks)
                and bool(sitting))
    questions = answered_objective + writing_texts
    paper = len(sitting) + len(writing_marks)
    # One or two answers are not a placement. The A1 block is the minimum
    # evidence needed for even a provisional estimate; below it the result is
    # explicitly insufficient rather than a false Pre-A1/A1 judgement.
    minimum = len(band_ids("A1"))
    reliable = questions >= minimum
    overall = (level_from(earned, out_of) or PRE) if reliable else None
    status = ("confirmed" if reliable and complete and
              _confidence(objective_right, objective_total)["confidence"] == "high"
              else "provisional" if reliable else "insufficient")
    if reliable and not complete:
        status = "provisional"
    strengths = [s for s in skills if skills[s]["band"] and BANDS.index(skills[s]["band"]) >=
                 (BANDS.index(overall) if overall in BANDS else 0)]
    development = [s for s in skills if skills[s]["band"] and
                   (overall not in BANDS or BANDS.index(skills[s]["band"]) < BANDS.index(overall))]
    missing = []
    if not reliable:
        missing.append(f"At least {minimum} answered items are needed for a provisional estimate.")
    if not complete:
        missing.append(f"{max(0, len(sitting) - answered_objective)} objective item(s) unanswered")
        if writing_texts < len(writing_marks):
            missing.append(f"{len(writing_marks) - writing_texts} writing task(s) unanswered")
    if len(route(answers)) < len(BANDS):
        missing.append("Upper-band evidence was not opened; the result is capped by the route.")
    next_stage = _next_stage(overall, development)
    learner_feedback = {
        "summary": (f"Working estimate: {overall}." if overall else
                    "Not enough evidence for a reliable estimate yet."),
        "strengths": strengths[:2], "priorities": development[:2],
        "next": next_stage,
    }
    return {
        "overall": overall, "status": status,
        "earned": round(earned, 2), "out_of": out_of,
        "right": objective_right, "objective_total": objective_total,
        "questions": questions, "paper": paper,
        "complete": complete, "route": route(answers),
        "skills": skills, "strengths": strengths, "development": development,
        "missing_evidence": missing, "feedback": learner_feedback,
        "confidence": _confidence(objective_right, objective_total),
        "next_stage": next_stage,
        "method": "Fluentify blueprint: exact objective count plus four-point writing rubric, read against full-bank cutoffs.",
    }


def _next_stage(level: str | None, development: list[str]) -> str:
    if not level:
        return "Complete a few questions and a short writing sample first."
    if level == PRE:
        return "Start with A1 everyday listening, present simple and 500 high-frequency words."
    if level == "A1":
        return "Build A2 past-tense narration and common travel/shopping vocabulary."
    if level == "A2":
        return "Build B1 connected explanations: present perfect, first conditional and opinion writing."
    if level == "B1":
        return "Build B2 argument and inference: passive, conditionals, linking and longer writing."
    if level == "B2":
        return "Build C1 flexibility: nuanced register, complex syntax and precise paraphrase."
    return "Sustain C1 with unscripted discussion, idiom and editing for register and nuance."


def new_state() -> dict:
    return {"answers": {}, "writing": {}, "started_at": None}


def progress(state: dict) -> dict:
    s = summary(state)
    return {"answered": s["questions"], "paper": s["paper"],
            "remaining": max(0, s["paper"] - s["questions"]),
            "route": s["route"], "status": s["status"],
            "complete": s["complete"],
            "should_stop": s["complete"]}
