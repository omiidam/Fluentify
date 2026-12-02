"""Evidence-based writing evaluation with strict validation and caching.

The model receives only the target descriptor, the adjacent descriptor and the
task rubric. It returns compact JSON scores plus exact excerpts. Python rejects
invented evidence, maps scores to a CEFR band, caps it at the target, and keeps
the final placement with the assessment engine. Identical responses are served
from the stored evaluation without a second API call.
"""

from __future__ import annotations

import hashlib
import json
import re

from .. import db, security
from ..auth import ApiError, iso
from . import assessment_engine as engine
from . import budget as token_budget
from . import prompts, provider, usage

LEVELS = ["PRE", "A1", "A2", "B1", "B2", "C1", "C2"]
CRITERIA = {"task_achievement": 0.35, "coherence": 0.20,
            "vocabulary": 0.20, "grammar": 0.25}
MAX_RESPONSE = 8000
MIN_WORDS = 5


def _bank() -> dict:
    return engine.bank()


def normalize_target(value) -> str:
    target = str(value or "B1").strip().upper().replace("_", "-")
    if target in ("PRE", "PRE-A1", "PREA1"):
        return "PRE"
    return target if target in LEVELS[1:] else "B1"


def _adjacent(target: str) -> str | None:
    if target == "PRE":
        return "A1"
    if target == "C2":
        return "C1"
    if target not in LEVELS[1:]:
        return None
    index = LEVELS.index(target)
    if index + 1 < len(LEVELS):
        return LEVELS[index + 1]
    return LEVELS[index - 1]


def descriptors(target: str, include_adjacent: bool = True) -> str:
    """Target and, when budget allows, one comparison band."""
    target = normalize_target(target)
    adjacent = _adjacent(target) if include_adjacent else None
    bank = _bank()
    parts = []
    writing = next((s for s in bank.get("skills", []) if s.get("id") == "writing"), None)
    levels = []
    for level in [target, adjacent]:
        if not level:
            continue
        effective = "A1" if level == "PRE" else "C1" if level == "C2" else level
        if effective not in [name for name, _ in levels]:
            levels.append((effective, level))
    for level, original in levels:
        can = None
        if writing:
            can = (writing.get("canDo") or {}).get(level)
        if not can:
            band = next((b for b in bank.get("bands", []) if b.get("id") == level), None)
            can = (band or {}).get("can")
        if can:
            label = original if original != level else level
            parts.append(f"{label}: {str((can or {}).get('en') or can)[:300]}")
    return "\n".join(parts)


def rubric_text(target: str = "B1") -> tuple[str, str]:
    """Target writing scale plus the four visible rubric points, compact."""
    target = normalize_target(target)
    scale_level = target if target in LEVELS[1:] else ("A1" if target == "PRE" else "C1")
    bank = _bank()
    scale = (bank.get("writingScale") or {}).get(scale_level) or {}
    rubric = bank.get("rubric") or []
    points = []
    for index, row in enumerate(rubric):
        if isinstance(row, dict):
            text = str((row.get("text") or {}).get("en") or "")[:30]
            if text:
                points.append(f"{index + 1}: {text}")
    scale_text = f"{scale_level}: {scale.get('words', 30)} words, {scale.get('sentences', 3)} sentences."
    return (scale_text + " " + "; ".join(points)), f"level_test.json#writingScale:{scale_level}"


def _extract_json(text: str) -> dict:
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("no JSON object")
    data = json.loads(text[start:end + 1])
    if not isinstance(data, dict):
        raise ValueError("not an object")
    return data


def _strings(value, limit: int = 4) -> list[str]:
    if not isinstance(value, list):
        return []
    return [str(v)[:400] for v in value if str(v).strip()][:limit]


def _validate(raw: dict, response: str, target: str) -> dict:
    raw_scores = raw.get("scores")
    if not isinstance(raw_scores, dict):
        raw_scores = raw.get("criteria")
    if not isinstance(raw_scores, dict):
        # Budget-compact shape: s=[task,coherence,vocab,grammar].
        if isinstance(raw.get("s"), list) and len(raw["s"]) == len(CRITERIA):
            raw_scores = dict(zip(CRITERIA, raw["s"]))
        else:
            raise ValueError("scores missing")
    scores = {}
    for name in CRITERIA:
        item = raw_scores.get(name)
        if isinstance(item, dict):
            score = item.get("score")
        else:
            score = item
        if isinstance(score, bool):
            raise ValueError(f"criterion {name} score invalid")
        try:
            score = int(score)
        except (TypeError, ValueError):
            raise ValueError(f"criterion {name} score invalid")
        if not 0 <= score <= 5:
            raise ValueError(f"criterion {name} out of range")
        scores[name] = score

    # Evidence must quote the response. Invented excerpts are dropped, and an
    # evaluation with no verifiable evidence is not treated as reliable.
    normalized_response = re.sub(r"\s+", " ", response).lower()
    evidence = []
    evidence_rows = raw.get("evidence") or []
    if not evidence_rows and isinstance(raw.get("e"), list) and len(raw["e"]) == 3:
        evidence_rows = [{"criterion": raw["e"][0],
                          "response_excerpt": raw["e"][1],
                          "observation": raw["e"][2]}]
    for row in evidence_rows:
        if not isinstance(row, dict):
            continue
        excerpt = str(row.get("response_excerpt") or "").strip()[:500]
        criterion = str(row.get("criterion") or "").strip()
        observation = str(row.get("observation") or "").strip()[:400]
        if not excerpt or criterion not in CRITERIA:
            continue
        if re.sub(r"\s+", " ", excerpt).lower() not in normalized_response:
            continue
        evidence.append({"criterion": criterion, "response_excerpt": excerpt,
                         "observation": observation})
    evidence = evidence[:6]

    confidence_raw = raw.get("confidence", raw.get("conf"))
    if isinstance(confidence_raw, str):
        label = confidence_raw.lower().strip()
        if label not in ("low", "medium", "high"):
            label = "medium"
        confidence_score = {"low": 0.35, "medium": 0.65, "high": 0.9}[label]
        confidence_label = label
    else:
        try:
            confidence_score = float(confidence_raw)
        except (TypeError, ValueError):
            confidence_score = 0.0
        confidence_score = max(0.0, min(confidence_score, 1.0))
        confidence_label = ("high" if confidence_score >= 0.8 else
                            "medium" if confidence_score >= 0.5 else "low")

    validity = str(raw.get("validity") or "sufficient").lower()
    if validity not in ("sufficient", "insufficient"):
        validity = "sufficient"
    raw_estimate = str(raw.get("estimated_level") or raw.get("lvl") or "").strip().upper()
    estimate = (normalize_target(raw_estimate)
                if raw_estimate in ("PRE", "PRE-A1", "PREA1", "A1", "A2", "B1",
                                    "B2", "C1", "C2") else None)
    review = bool(raw.get("needs_human_review") or raw.get("human_review")
                  or raw.get("rev"))
    if not evidence:
        review = True
    return {
        "validity": validity,
        "scores": scores,
        # Backwards-compatible shape for the existing admin/learner surface.
        "criteria": {name: {"score": score,
                            "evidence": next((e["response_excerpt"] for e in evidence
                                              if e["criterion"] == name), "")}
                     for name, score in scores.items()},
        "evidence": evidence,
        "errors": _strings(raw.get("errors"), 4),
        "strengths": _strings(raw.get("strengths"), 3),
        "development": _strings(raw.get("development"), 3),
        "estimated_level": estimate,
        "confidence": confidence_label,
        "confidence_score": round(confidence_score, 2),
        "needs_human_review": review,
        "skills_evaluated": ["writing", "grammar", "vocabulary"],
        "skills_not_evaluated": {
            "reading": "No reading task evidence in this evaluation.",
            "listening": "No listening task evidence in this evaluation.",
            "speaking": "Text cannot establish pronunciation or spoken fluency.",
        },
    }


def engine_level(validated: dict, target: str) -> dict:
    if validated.get("validity") == "insufficient":
        return {"weighted_score": None, "mapped_level": None,
                "target_level": target, "final_level": None,
                "human_review": True, "method": "insufficient evidence"}
    weighted = sum(validated["scores"][name] * weight
                   for name, weight in CRITERIA.items())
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
    target = normalize_target(target)
    final = LEVELS[min(LEVELS.index(mapped), LEVELS.index(target))]
    review = (validated["needs_human_review"] or validated["confidence_score"] < 0.55
              or validated["validity"] != "sufficient")
    return {"weighted_score": round(weighted, 2), "mapped_level": mapped,
            "target_level": target, "final_level": final, "human_review": review,
            "method": "weighted criteria -> CEFR band, capped at the target level"}


def feedback(validated: dict, result: dict, audience: str = "adult") -> dict:
    level = result.get("final_level")
    if not level:
        return {"level": None, "summary": "There was not enough English to judge reliably.",
                "strengths": [], "priorities": ["Write a little more, then try again."],
                "corrections": [], "audience": audience}
    priorities = validated["development"][:2] or validated["errors"][:2]
    corrections = validated["errors"][:2]
    if audience == "kids":
        summary = f"Nice work. Your writing looks like {level} for this task."
        priorities = priorities[:1]
        corrections = corrections[:1]
    else:
        summary = (f"Estimated {level} for this task. "
                   f"Confidence: {validated['confidence']}. "
                   f"The final placement is the assessment engine's.")
    return {"level": level, "summary": summary,
            "strengths": validated["strengths"][:2], "priorities": priorities,
            "corrections": corrections, "audience": audience,
            "note": "This is evidence for one task, not an official certificate."}


def _local_evaluation(task: str, response: str, target: str,
                        audience: str, reason: str, budget=None) -> dict:
    """Bounded local rubric fallback when no model answer can be emitted.

    This uses the existing four-point writing rubric, not an invented examiner
    judgement. It never advances a learner on an unvalidated model answer and
    asks for human review.
    """
    pseudo = {"skill": "writing", "band": target if target in LEVELS else "B1",
              "needs": [], "tokens": 30}
    mark = engine.mark_writing(pseudo, response)
    words = len(re.findall(r"[A-Za-z][A-Za-z'\u2019-]*", response))
    sentences = len([p for p in re.split(r"[.!?]+", response) if p.strip()])
    links = len(re.findall(r"\b(?:because|however|although|therefore|so|but|and|which|while)\b",
                          response, re.I))
    unique = len({w.lower() for w in re.findall(r"[A-Za-z][A-Za-z'\u2019-]*", response)})
    density = unique / max(1, words)
    scores = {
        "task_achievement": 3 if mark["points"] >= 2 else 2,
        "coherence": 3 if links >= 2 else 2,
        "vocabulary": 3 if density >= 0.6 else 2,
        "grammar": max(1, 4 - min(2, len(mark["slips"]))),
    }
    validated = {
        "validity": "sufficient" if words >= MIN_WORDS else "insufficient",
        "scores": scores,
        "criteria": {k: {"score": v, "evidence": ""} for k, v in scores.items()},
        "evidence": [], "errors": list(mark["slips"][:2]),
        "strengths": ["clear sentences"] if sentences >= 2 else [],
        "development": ["add linking words"] if links < 2 else ["widen vocabulary"],
        "estimated_level": None, "confidence": "low",
        "confidence_score": 0.35, "needs_human_review": True,
        "skills_evaluated": ["writing", "grammar", "vocabulary"],
        "skills_not_evaluated": {
            "reading": "No reading task evidence in this evaluation.",
            "listening": "No listening task evidence in this evaluation.",
            "speaking": "Text cannot establish pronunciation or spoken fluency.",
        },
    }
    result = engine_level(validated, target)
    return {"evaluation_id": None, "availability": "local_rubric",
            "evaluation": validated, "engine": result,
            "feedback": feedback(validated, result, audience),
            "budget": budget.as_dict() if budget is not None else {
                "input_limit": 300, "output_limit": 300},
            "model_does_not_place": True, "cached": False,
            "limitation": reason,
            "note": "The local four-point rubric was used; no unvalidated model "
                    "answer was substituted, and human review is required."}


def _hash(task: str, response: str, target: str, audience: str) -> str:
    payload = "\x1f".join([task, response, target, audience,
                            prompts.ASSESSMENT_SCHEMA_VERSION])
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _cached(response_hash: str, target: str) -> dict | None:
    with db.db() as conn:
        row = conn.execute(
            "SELECT * FROM ai_assessments WHERE response_hash=? AND target_level=?"
            " AND schema_valid=1 AND validity='sufficient' AND human_review=0"
            " ORDER BY created_at DESC LIMIT 1", (response_hash, target)).fetchone()
    if not row:
        return None
    try:
        validated = json.loads(row["result"])
        saved_feedback = json.loads(row["feedback"] or "{}")
    except ValueError:
        return None
    result = engine_level(validated, target)
    return {"evaluation_id": row["id"], "evaluation": validated,
            "engine": result, "feedback": saved_feedback,
            "cached": True, "model": row["model"],
            "rubric_source": row["rubric_source"],
            "model_does_not_place": True,
            "note": "Reused a validated evaluation of the identical response and rubric."}


def _audience(principal, payload: dict, admin: bool) -> str:
    if not admin:
        return str(principal["audience"] or "adult")
    user_id = str(payload.get("user_id") or "")
    if not user_id:
        return str(principal.get("audience") or "adult")
    with db.db() as conn:
        row = conn.execute("SELECT audience FROM users WHERE id=?", (user_id,)).fetchone()
    if not row:
        raise ApiError(404, "not_found", "No such learner.")
    return row["audience"]


def evaluate(principal, payload: dict, *, admin: bool = False) -> dict:
    task = str(payload.get("task") or "").strip()
    response = str(payload.get("response") or "").strip()
    raw_target = str(payload.get("target_level") or "B1").strip()
    target = normalize_target(raw_target)
    transcript = str(payload.get("speaking_transcript") or "").strip()
    if len(task) < 10:
        raise ApiError(400, "invalid_task", "Provide the assessment task.")
    if len(task) > 600 or len(response) > 5000 or len(transcript) > 800:
        raise ApiError(
            413, "assessment_input_too_long",
            "This assessment sample is too long for the 300-token interaction; "
            "submit a shorter task/response rather than having it truncated.")
    if normalize_target(raw_target) == "B1" and raw_target.strip().upper() not in (
            "B1", "PRE", "PRE-A1", "PREA1", "A1", "A2", "B2", "C1", "C2"):
        raise ApiError(400, "invalid_level", "Unknown target CEFR level.")
    audience = _audience(principal, payload, admin)
    user_id = (str(payload.get("user_id") or principal["id"]) if admin
               else principal["id"])
    words = len(re.findall(r"[A-Za-z][A-Za-z'\u2019-]*", response))
    if len(response) < 20 or words < MIN_WORDS:
        # Deterministic insufficient-evidence result; no model call at all.
        return {"evaluation_id": None, "availability": "insufficient",
                "evaluation": {"validity": "insufficient", "scores": {},
                               "criteria": {}, "evidence": [], "errors": [],
                               "strengths": [], "development": [],
                               "confidence": "low", "needs_human_review": True},
                "engine": {"final_level": None, "human_review": True,
                           "method": "insufficient evidence"},
                "feedback": {"level": None,
                              "summary": "Write a little more so there is evidence to assess.",
                              "strengths": [], "priorities": ["Write at least one full sentence."],
                              "corrections": []},
                "model_does_not_place": True, "cached": False,
                "note": "Nothing was sent to the model."}
    rubric, rubric_source = rubric_text(target)
    response_hash = _hash(task, response, target, audience)
    cached = _cached(response_hash, target)
    if cached:
        cached["feedback"] = feedback(cached["evaluation"], cached["engine"], audience)
        budget = token_budget.InteractionBudget()
        budget.local_hits = 1
        budget.stop("cached_evaluation")
        cached["budget"] = budget.as_dict()
        usage.record(subject_type="user", subject_id=user_id, mode="assessment",
                     operation="evaluate_cached", tool_calls=0,
                     assessment_id=cached["evaluation_id"], validity="sufficient",
                     schema_valid=True, budget=budget)
        return cached
    usage.check_budget(user_id)
    if not provider.provider.configured:
        raise ApiError(503, "ai_unavailable",
                       "Assessment intelligence is not configured; objective scoring still works.")
    budget = token_budget.InteractionBudget()
    descriptor_text = descriptors(target, include_adjacent=False)
    messages = prompts.assessment_messages(
        task, response, target, rubric, transcript, descriptors=descriptor_text,
        audience=audience)
    if not budget.can_call(messages, prompts.MAX_OUTPUT["assessment"]):
        budget.stop("input_budget")
        usage.record(subject_type="user", subject_id=user_id, mode="assessment",
                     operation="evaluate_written", success=False,
                     error_code="input_budget", validity="insufficient",
                     schema_valid=False, budget=budget)
        return {"evaluation_id": None, "availability": "input_budget",
                "evaluation": {"validity": "insufficient", "scores": {},
                               "criteria": {}, "evidence": [], "errors": [],
                               "strengths": [], "development": [],
                               "confidence": "low", "needs_human_review": True},
                "engine": {"final_level": None, "human_review": True,
                           "method": "300-token input budget"},
                "feedback": {"level": None,
                              "summary": "This response is too long for the 300-token model budget.",
                              "strengths": [], "priorities": ["Use a shorter sample."],
                              "corrections": []},
                "budget": budget.as_dict(), "model_does_not_place": True,
                "cached": False,
                "note": "No model call was made; the deterministic level test is unaffected."}
    try:
        completion = budget.complete(
            provider.provider, messages, max_tokens=prompts.MAX_OUTPUT["assessment"],
            temperature=0.0, json_mode=True)
        validated = _validate(_extract_json(completion.text), response, target)
    except token_budget.BudgetError as exc:
        usage.record(subject_type="user", subject_id=user_id, mode="assessment",
                     operation="evaluate_written", success=False, error_code=exc.code,
                     validity="insufficient", schema_valid=False, budget=budget)
        return {"evaluation_id": None, "availability": "input_budget",
                "evaluation": {"validity": "insufficient", "scores": {},
                               "criteria": {}, "evidence": [], "errors": [],
                               "strengths": [], "development": [],
                               "confidence": "low", "needs_human_review": True},
                "engine": {"final_level": None, "human_review": True,
                           "method": "300-token budget"},
                "feedback": {"level": None, "summary": exc.message,
                              "strengths": [], "priorities": ["Use a shorter sample."],
                              "corrections": []},
                "budget": budget.as_dict(), "model_does_not_place": True,
                "cached": False,
                "note": "No usable model call was completed; deterministic scoring is unaffected."}
    except provider.LlmError as exc:
        if exc.code in ("malformed_response", "provider_error"):
            budget.stop("model_output_unusable")
            usage.record(subject_type="user", subject_id=user_id, mode="assessment",
                         operation="evaluate_written", success=False,
                         error_code=exc.code, validity="local",
                         schema_valid=False, budget=budget)
            return _local_evaluation(
                task, response, target, audience,
                "The model output could not fit the 300-token interaction. "
                "No model answer is shown.", budget)
        code = exc.code
        usage.record(subject_type="user", subject_id=user_id, mode="assessment",
                     operation="evaluate_written", success=False, error_code=code,
                     validity="invalid", schema_valid=False, budget=budget)
        raise ApiError(502, "assessment_failed",
                       "The evaluator could not produce a valid scored response. "
                       "Nothing was saved; try again or use human review.")
    except ValueError as exc:
        code = "invalid_model_output"
        usage.record(subject_type="user", subject_id=user_id, mode="assessment",
                     operation="evaluate_written", success=False, error_code=code,
                     validity="invalid", schema_valid=False, budget=budget)
        raise ApiError(502, "assessment_failed",
                       "The evaluator could not produce a valid scored response. "
                       "Nothing was saved; try again or use human review.")
    result = engine_level(validated, target)
    fb = feedback(validated, result, audience)
    evaluation_id = security.new_id("eval")
    with db.db() as conn:
        conn.execute(
            "INSERT INTO ai_assessments(id, user_id, task, response, target_level,"
            " rubric_source, result, engine_level, human_review, model, created_at,"
            " response_hash, prompt_version, schema_valid, validity, input_tokens,"
            " output_tokens, latency_ms, calls, feedback)"
            " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (evaluation_id, user_id, task, response, target, rubric_source,
             json.dumps(validated, ensure_ascii=False), result["final_level"],
             1 if result["human_review"] else 0, completion.model, iso(),
             response_hash, prompts.ASSESSMENT_SCHEMA_VERSION,
             1 if validated["validity"] == "sufficient" else 0,
             validated["validity"], completion.input_tokens, completion.output_tokens,
             completion.latency_ms, 1, json.dumps(fb, ensure_ascii=False)))
        db.audit(conn, None, "system", "ai.assessment", user_id,
                 {"evaluation": evaluation_id, "level": result["final_level"],
                  "validity": validated["validity"]})
    usage.record(subject_type="user", subject_id=user_id, mode="assessment",
                 operation="evaluate_written", completion=completion, tool_calls=0,
                 assessment_id=evaluation_id, validity=validated["validity"],
                 schema_valid=True, budget=budget)
    return {"evaluation_id": evaluation_id, "evaluation": validated,
            "engine": result, "feedback": fb, "cached": False,
            "budget": budget.as_dict(),
            "rubric_source": rubric_source,
            "descriptor_source": f"level_test.json#descriptors:{target}",
            "model_does_not_place": True,
            "note": "Final placement is the engine's, capped at the target; low "
                    "confidence requires human review."}
