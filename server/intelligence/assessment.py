"""CEFR-aligned writing evaluation.

The model scores criteria and quotes evidence. Python validates the schema,
computes the criterion average, maps it to a CEFR band, and clamps the result so
the model can never place a learner above the evidence. The final placement is
the engine's, not the model's, and low confidence forces human review.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from .. import config, db, security
from ..auth import ApiError, iso
from . import prompts, provider, usage

LEVELS = ["PRE", "A1", "A2", "B1", "B2", "C1", "C2"]
WEIGHTS = {"task_achievement": 0.35, "coherence": 0.20,
           "vocabulary": 0.20, "grammar": 0.25}
MAX_RESPONSE = 8000


def rubric_text() -> tuple[str, str]:
    try:
        data = json.loads(Path(config.ROOT / "level_test.json").read_text(encoding="utf-8"))
        rubric = data.get("writingScale") or data.get("rubric") or {}
        return json.dumps(rubric, ensure_ascii=False), "level_test.json#writingScale"
    except (OSError, ValueError):
        return ("Scores 0-5: task achievement, coherence, vocabulary, grammar. "
                "4-5 meets the target CEFR level; below 4 does not."), "builtin"


def _extract_json(text: str) -> dict:
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("no JSON object")
    data = json.loads(text[start:end + 1])
    if not isinstance(data, dict):
        raise ValueError("not an object")
    return data


def _validate(raw: dict) -> dict:
    criteria = raw.get("criteria")
    if not isinstance(criteria, dict):
        raise ValueError("criteria missing")
    clean = {}
    for name in WEIGHTS:
        item = criteria.get(name)
        if not isinstance(item, dict):
            raise ValueError(f"criterion {name} missing")
        try:
            score = int(item.get("score"))
        except (TypeError, ValueError):
            raise ValueError(f"criterion {name} score invalid")
        if not 0 <= score <= 5:
            raise ValueError(f"criterion {name} out of range")
        evidence = str(item.get("evidence") or "").strip()[:600]
        clean[name] = {"score": score, "evidence": evidence}
    def strings(key, limit=8):
        value = raw.get(key)
        return [str(v)[:400] for v in value][:limit] if isinstance(value, list) else []
    try:
        confidence = float(raw.get("confidence"))
    except (TypeError, ValueError):
        confidence = 0.0
    return {
        "criteria": clean,
        "errors": strings("errors"),
        "strengths": strings("strengths"),
        "development": strings("development"),
        "confidence": round(max(0.0, min(confidence, 1.0)), 2),
        "human_review": bool(raw.get("human_review")),
    }


def engine_level(validated: dict, target: str) -> dict:
    weighted = sum(validated["criteria"][name]["score"] * weight
                   for name, weight in WEIGHTS.items())
    if weighted < 1.0:
        mapped = "PRE"
    elif weighted < 1.8:
        mapped = "A1"
    elif weighted < 2.6:
        mapped = "A2"
    elif weighted < 3.35:
        mapped = "B1"
    elif weighted < 4.1:
        mapped = "B2"
    elif weighted < 4.7:
        mapped = "C1"
    else:
        mapped = "C2"
    target = target if target in LEVELS else "B1"
    final = LEVELS[min(LEVELS.index(mapped), LEVELS.index(target))]
    review = validated["human_review"] or validated["confidence"] < 0.55
    return {"weighted_score": round(weighted, 2), "mapped_level": mapped,
            "target_level": target, "final_level": final, "human_review": review,
            "method": "weighted criteria -> CEFR band, capped at the target level"}


def evaluate(principal, payload: dict, *, admin: bool = False) -> dict:
    task = str(payload.get("task") or "").strip()[:3000]
    response = str(payload.get("response") or "").strip()[:MAX_RESPONSE]
    target = str(payload.get("target_level") or "B1").upper()[:3]
    transcript = str(payload.get("speaking_transcript") or "").strip()[:4000]
    if len(task) < 10:
        raise ApiError(400, "invalid_task", "Provide the assessment task.")
    if len(response) < 20:
        raise ApiError(400, "invalid_response", "The learner response is too short.")
    if target not in LEVELS:
        raise ApiError(400, "invalid_level", "Unknown target CEFR level.")
    user_id = principal["id"] if not admin else str(payload.get("user_id") or principal["id"])
    usage.check_budget(user_id)
    rubric, rubric_source = rubric_text()
    if not provider.provider.configured:
        raise ApiError(503, "ai_unavailable",
                       "Assessment intelligence is not configured; objective scoring still works.")
    messages = prompts.assessment_messages(task, response, target, rubric, transcript)
    try:
        completion = provider.provider.complete(
            messages, max_tokens=prompts.MAX_OUTPUT["assessment"],
            temperature=0.0, json_mode=True)
        validated = _validate(_extract_json(completion.text))
        usage.record(subject_type="user", subject_id=user_id, mode="assessment",
                     operation="evaluate_written", completion=completion, tool_calls=0)
    except (provider.LlmError, ValueError) as exc:
        code = getattr(exc, "code", "invalid_model_output")
        usage.record(subject_type="user", subject_id=user_id, mode="assessment",
                     operation="evaluate_written", success=False, error_code=code)
        raise ApiError(502, "assessment_failed",
                       "The evaluator could not produce a valid scored response. "
                       "Nothing was saved; try again or use human review.")
    result = engine_level(validated, target)
    evaluation_id = security.new_id("eval")
    with db.db() as conn:
        conn.execute(
            "INSERT INTO ai_assessments(id, user_id, task, response, target_level,"
            " rubric_source, result, engine_level, human_review, model, created_at)"
            " VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (evaluation_id, user_id, task, response, target, rubric_source,
             json.dumps(validated, ensure_ascii=False), result["final_level"],
             1 if result["human_review"] else 0, completion.model, iso()))
        db.audit(conn, None, "system", "ai.assessment", user_id,
                 {"evaluation": evaluation_id, "level": result["final_level"]})
    return {"evaluation_id": evaluation_id, "evaluation": validated,
            "engine": result, "rubric_source": rubric_source,
            "model_does_not_place": True,
            "note": "Final placement is the engine's, capped at the target; low "
                    "confidence requires human review."}
