"""The finished sitting: marked by Python, read by DeepSeek, then stored.

The page marks its own paper, and until now that was the only copy of the
result: the level, the skill bands and the writing marks lived in the device's
storage and nothing on the server knew the assessment had happened. The plan
endpoint received a result the page had computed and asked DeepSeek how to
order sections; it never saw the answers behind the result.

This module closes that gap without taking the level away from the engine:

* the evidence the page submits - every answer and every writing sample - is
  re-marked here by ``assessment_engine``, so the stored level is Python's and
  a page that claims a higher band than its answers support stores the band the
  answers support;
* one compact DeepSeek call reads the *same* evidence and names, per tested
  skill, the main weakness and one strength. It is never asked for the level and
  can never move it; when it volunteers a level that disagrees, both are
  recorded and the engine's stands;
* the evaluation is stored once per (owner, assessment, version), so a repeated
  submission is a read, not a second call, and the study plan generated from the
  same result is attached to it;
* an unfinished or too-short sitting is stored as ``insufficient`` with no
  level, never as an invented band.

Everything is bounded by the existing interaction budget: one call, no retries,
the 300-token ceiling, and an engine-only evaluation when the budget or the
provider says no.
"""

from __future__ import annotations

import hashlib
import json
import re

from .. import db, security
from ..auth import ApiError, iso
from . import assessment_engine as engine
from . import budget as token_budget
from . import prompts, provider, study_plan, study_plan_ai, usage

SCHEMA_VERSION = "2026-12-06.1"
MAX_ANSWERS = 200
MAX_WRITING = 10
MAX_TEXT = 5000

# Skills the paper prints but cannot mark from text. Saying so is part of the
# result, not an omission from it.
UNTESTED = {
    "speaking": ("Speaking is practice only in this paper; text cannot establish "
                 "pronunciation or spoken fluency."),
    "listening": "No listening item was answered, so listening was not evaluated.",
    "reading": "No reading item was answered, so reading was not evaluated.",
}


def _owner(value) -> str:
    text = str(value or "").strip()
    if not re.fullmatch(r"(user|device):[A-Za-z0-9_-]{1,64}", text):
        raise ApiError(401, "auth_required",
                       "Sign in, or send this install's sync key.")
    return text


def _subject(owner: str) -> tuple[str, str]:
    kind, _, ident = owner.partition(":")
    return ("device" if kind == "device" else "user"), ident


# ------------------------------------------------------------------ evidence

def _state(answers, writing) -> tuple[dict, int]:
    """The engine's own state, rebuilt from what the page actually answered.

    Unknown item ids, answers of the wrong type and text that no writing task
    owns are dropped rather than guessed at: the recomputed result must be
    supported by evidence that exists in the approved bank.
    """
    state = engine.new_state()
    used = 0
    for item_id, value in list((answers or {}).items())[:MAX_ANSWERS]:
        item = engine.item_by_id(str(item_id))
        if not item:
            continue
        try:
            clean = engine.validate_answer(item, value)
        except ApiError:
            continue
        used += 1
        if item.get("kind") == "shortwriting":
            state["writing"][item["id"]] = {
                "text": clean, "mark": engine.mark_writing(item, clean)}
        else:
            state["answers"][item["id"]] = clean
    for item_id, text in list((writing or {}).items())[:MAX_WRITING]:
        item = engine.item_by_id(str(item_id))
        if not item or item.get("skill") != "writing":
            continue
        body = str(text or "")[:MAX_TEXT].strip()
        if not body:
            continue
        used += 1
        state["writing"][item["id"]] = {
            "text": body, "mark": engine.mark_writing(item, body)}
    return state, used


def _hash(at: str, state: dict) -> str:
    payload = json.dumps([at, state.get("answers"), state.get("writing")],
                         sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _canonical(at: str, summary: dict) -> dict:
    """The result shape the planner and the plan store already understand."""
    skills = {}
    for name, row in (summary.get("skills") or {}).items():
        skills[name] = {"band": row.get("band"), "share": row.get("share", 0),
                        "right": row.get("right"), "total": row.get("total")}
    return {"at": at, "overall": summary.get("overall"), "skills": skills}


def _claimed(result: dict) -> dict:
    return result if isinstance(result, dict) else {}


def _drift(claimed: dict, summary: dict) -> str:
    """Where the page's own marking and Python's recomputation differ.

    A page from an older build, or a hand-edited storage entry, must not be
    able to store a band its answers do not support. The difference is kept on
    the row rather than thrown away, so it can be investigated.
    """
    rows = []
    mine = study_plan.normalize_band(summary.get("overall"))
    theirs = study_plan.normalize_band(claimed.get("overall"))
    if theirs and theirs != mine:
        rows.append(f"overall: page {theirs}, engine {mine or 'insufficient'}")
    claimed_skills = claimed.get("skills") if isinstance(claimed.get("skills"), dict) else {}
    for name, row in (summary.get("skills") or {}).items():
        their_row = claimed_skills.get(name)
        their_band = (study_plan.normalize_band(their_row.get("band"))
                      if isinstance(their_row, dict) else None)
        my_band = study_plan.normalize_band(row.get("band"))
        if their_band and their_band != my_band:
            rows.append(f"{name}: page {their_band}, engine {my_band or 'none'}")
    return "; ".join(rows[:4])


EVIDENCE_MAX = 10
EVIDENCE_WRONG = 7


def _clip(text: str, limit: int = 60) -> str:
    """A quote that stops at a word, and says so, instead of mid-word."""
    text = " ".join(str(text).split())
    if len(text) <= limit:
        return text
    cut = text[:limit].rsplit(" ", 1)[0].rstrip(" ,.;:")
    return (cut or text[:limit].rstrip()) + "\u2026"


def _shown_answer(item: dict, value) -> str:
    """What the learner picked or typed, in words rather than an index.

    A selected-response answer is stored as the option's position; printing
    "2" in a learner's report would be a machine's note, not theirs.
    """
    if item.get("kind") in ("mcq", "error"):
        options = item.get("options") or []
        try:
            index = int(value)
        except (TypeError, ValueError):
            return _clip(value)
        if 0 <= index < len(options):
            option = options[index]
            if isinstance(option, dict):
                option = option.get("text") or option.get("label") or ""
            return _clip(option)
        return f"option {index + 1}"
    if isinstance(value, list):
        return _clip(" ".join(str(x) for x in value))
    return _clip(value)


def _evidence_row(item: dict, band: str, value) -> dict:
    """One answered item, as the learner's own report can show it."""
    answer = _shown_answer(item, value)
    descriptor = item.get("descriptor")
    if isinstance(descriptor, dict):
        criterion = str(descriptor.get("en") or "")[:120]
    else:
        criterion = str(descriptor or "")[:120]
    subskill = item.get("subskill")
    if isinstance(subskill, dict):
        task = str(subskill.get("en") or "")
    else:
        task = str(subskill or "")
    return {
        "skill": str(item.get("skill") or ""),
        "band": band,
        "task": (task or str(item.get("taskType") or "item"))[:60],
        "prompt": str(item.get("prompt") or "")[:120],
        "answer": answer,
        "mark": "correct" if engine.is_correct(item, value) else "wrong",
        "criterion": criterion,
    }


def _evidence(state: dict, summary: dict) -> dict:
    """What the level was decided on, in the learner's own words.

    This is rendered deterministically from the answers that were stored with
    the evaluation — no model call, no invented explanation. The model's brief
    notes live beside it and are labelled as signals, not as this report.
    """
    wrong, right = [], []
    for band in engine.BANDS:
        for item_id in engine.band_ids(band):
            item = engine.item_by_id(item_id) or {}
            value = (state.get("answers") or {}).get(item_id)
            if not engine.has_answer(value):
                continue
            row = _evidence_row(item, band, value)
            (wrong if row["mark"] == "wrong" else right).append(row)
    room = max(0, EVIDENCE_MAX - min(len(wrong), EVIDENCE_WRONG))
    tasks = wrong[:EVIDENCE_WRONG] + right[:room]

    for mark in (summary.get("skills", {}).get("writing") or {}).get("marks") or []:
        if not mark.get("answered"):
            continue
        parts = (mark.get("mark") or {}).get("parts") or []
        failed = [str(p.get("id")) for p in parts if not p.get("ok")]
        body = str(((state.get("writing") or {}).get(mark.get("id")) or {}).get("text") or "")
        tasks.append({
            "skill": "writing", "band": mark.get("band"), "task": "writing task",
            "prompt": "", "answer": _clip(body), "mark": "partial" if failed else "rubric met",
            "criterion": "task achievement, coherence, vocabulary, grammar",
            "detail": f"{(mark.get('mark') or {}).get('words', 0)} words · "
                      f"{4 - len(failed)} of 4 rubric points",
            "failed_points": failed,
        })

    limits = list(summary.get("missing_evidence") or [])
    for name, row in (summary.get("skills") or {}).items():
        if not row.get("asked"):
            limits.append(UNTESTED.get(name, f"No {name} item was answered."))
    limits.append(UNTESTED["speaking"])
    limits.append("AI diagnostic signals are one model call about this evidence, "
                  "not an examiner report.")
    return {"tasks": tasks[:EVIDENCE_MAX + 5], "limits": limits,
            "note": "Built from the answers stored with this evaluation; no model call."}


def _misses(state: dict) -> list[str]:
    """The subskills behind the wrong answers, most frequent first."""
    counts = {}
    for band in engine.BANDS:
        for item_id in engine.band_ids(band):
            value = (state.get("answers") or {}).get(item_id)
            if not engine.has_answer(value):
                continue
            item = engine.item_by_id(item_id) or {}
            if engine.is_correct(item, value):
                continue
            label = f"{item.get('skill')}:{(item.get('subskill') or {}).get('en') or band}"
            counts[label] = counts.get(label, 0) + 1
    return [name for name, _ in sorted(counts.items(),
                                       key=lambda kv: (-kv[1], kv[0]))][:5]


# -------------------------------------------------------------------- model

def _payload(summary: dict, state: dict) -> str:
    """Only what a skill-level read needs, and nothing the bank did not measure."""
    skills = {}
    for name, row in (summary.get("skills") or {}).items():
        band = study_plan.normalize_band(row.get("band")) or "-"
        skills[name[:12]] = f"{band} {row.get('right')}/{row.get('total')}"
    payload = {"lvl": study_plan.normalize_band(summary.get("overall")) or "",
               "st": summary.get("status"), "sk": skills}
    wrong = _misses(state)
    if wrong:
        payload["miss"] = wrong[:3]
    # One sample, not five: the notes are about the learner's writing as a
    # whole, and every extra excerpt spends evidence the 300-token interaction
    # would have to drop somewhere else.
    for mark in (summary.get("skills", {}).get("writing") or {}).get("marks") or []:
        if not mark.get("answered"):
            continue
        body = str(((state.get("writing") or {}).get(mark.get("id")) or {}).get("text") or "")
        row = {"b": mark.get("band"),
               "n": (mark.get("mark") or {}).get("words") or 0,
               "x": body[:70]}
        slips = (mark.get("mark") or {}).get("slips") or []
        if slips:
            row["s"] = str(slips[0])[:50]
        payload["wr"] = row
        break
    missing = summary.get("missing_evidence") or []
    if missing:
        payload["ev"] = [str(missing[0])[:70]]
    return json.dumps(payload, separators=(",", ":"), ensure_ascii=False)


def _extract(text: str) -> dict:
    raw = str(text or "").strip()
    if raw.startswith("```"):
        raw = re.sub(r"^```[a-zA-Z]*\s*", "", raw)
        raw = re.sub(r"\s*```$", "", raw)
    start, end = raw.find("{"), raw.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("no JSON object")
    data = json.loads(raw[start:end + 1])
    if not isinstance(data, dict):
        raise ValueError("not an object")
    return data


def _notes(raw: dict, assessed: set[str]) -> dict:
    """Per-skill notes, restricted to skills the paper actually measured.

    Anything naming an unmeasured skill, quoting a fictional score or running
    past a short line is dropped: the notes decorate the engine's evaluation,
    they never extend it.
    """
    out = {"strengths": {}, "weaknesses": {}}
    pairs = (("w", "weaknesses"), ("weaknesses", "weaknesses"),
             ("s", "strengths"), ("strengths", "strengths"))
    for key, bucket in pairs:
        rows = raw.get(key)
        if not isinstance(rows, dict):
            continue
        for name, value in rows.items():
            name = str(name)[:20]
            if name not in assessed:
                continue
            texts = []
            if isinstance(value, list):
                texts = [str(v)[:160] for v in value if str(v).strip()][:2]
            elif isinstance(value, dict):
                text = str(value.get("text") or value.get("note") or "")[:160]
                texts = [text] if text.strip() else []
            else:
                text = str(value or "").strip()[:160]
                texts = [text] if text else []
            for text in texts:
                out[bucket].setdefault(name, []).append(text)
    return out


def _ask_model(owner: str, summary: dict, state: dict, client) -> dict:
    """One guarded call. Any refusal leaves the engine's result untouched."""
    model = {"level": None, "notes": None, "reason": "", "model": "", "budget": None}
    try:
        usage.check_budget(owner)
    except ApiError:
        model["reason"] = "rate_limited"
        return model
    budget = token_budget.InteractionBudget()
    model["budget"] = budget
    messages = prompts.sitting_messages(_payload(summary, state))
    if not budget.can_call(messages, prompts.MAX_OUTPUT["sitting"]):
        budget.stop("input_budget")
        model["reason"] = "input_budget"
        return model
    client = client or provider.provider
    if not getattr(client, "configured", False):
        model["reason"] = "not_configured"
        return model
    try:
        completion = budget.complete(
            client, messages, max_tokens=prompts.MAX_OUTPUT["sitting"],
            temperature=0.0, json_mode=True, no_thinking=True)
        data = _extract(completion.text)
    except token_budget.BudgetError as exc:
        budget.stop(getattr(exc, "code", "budget"))
        model["reason"] = getattr(exc, "code", "budget")
        return model
    except provider.LlmError as exc:
        budget.stop(exc.code)
        model["reason"] = exc.code
        return model
    except ValueError:
        budget.stop("invalid_model_output")
        model["reason"] = "invalid_model_output"
        return model
    assessed = {name for name, row in (summary.get("skills") or {}).items()
                if row.get("asked")}
    model["level"] = study_plan.normalize_band(data.get("lvl"))
    model["notes"] = _notes(data, assessed)
    model["model"] = getattr(completion, "model", "")
    return model


# ---------------------------------------------------------------- response

def _skills(summary: dict, notes: dict | None) -> tuple[dict, list[str], dict]:
    notes = notes or {"strengths": {}, "weaknesses": {}}
    skills, assessed, untested = {}, [], {}
    for name, row in (summary.get("skills") or {}).items():
        band = row.get("band")
        skills[name] = {
            "level": band,
            "band": band,
            "share": row.get("share", 0),
            "right": row.get("right"),
            "total": row.get("total"),
            "asked": row.get("asked", 0),
            "strengths": notes["strengths"].get(name, []),
            "weaknesses": notes["weaknesses"].get(name, []),
        }
        if row.get("asked"):
            assessed.append(name)
        else:
            untested[name] = UNTESTED.get(name, "No item for this skill was answered.")
    # Practice-only skills have no band of their own. They are printed as
    # measured-nothing rather than left out, so a reader can see they exist.
    for name in (engine.bank().get("blueprint") or {}).get("practice") or []:
        skills.setdefault(name, {"level": None, "band": None, "share": 0,
                                 "right": 0, "total": 0, "asked": 0,
                                 "strengths": [], "weaknesses": []})
    untested["speaking"] = UNTESTED["speaking"]
    return skills, assessed, untested


def _public(*, evaluation_id: str, at: str, assessment_id: str, owner: str,
            summary: dict, skills: dict, assessed: list[str], untested: dict,
            model: dict, disagreement: dict | None, drift: str,
            plan: dict | None, cached: bool, evidence: dict | None = None) -> dict:
    notes = model.get("notes") or {"strengths": {}, "weaknesses": {}}
    strengths = [f"{name}: {text}" for name, rows in notes["strengths"].items()
                 for text in rows][:3]
    weaknesses = [f"{name}: {text}" for name, rows in notes["weaknesses"].items()
                  for text in rows][:3]
    if not strengths:
        strengths = list(summary.get("strengths") or [])[:3]
    if not weaknesses:
        weaknesses = list(summary.get("development") or [])[:3]
    return {
        "evaluation_id": evaluation_id,
        "assessment_id": assessment_id,
        "assessment_version": SCHEMA_VERSION,
        "owner": owner,
        "at": at,
        "status": summary.get("status"),
        "overall_cefr_level": summary.get("overall"),
        "skills": skills,
        "skills_evaluated": assessed,
        "skills_not_evaluated": untested,
        "strengths": strengths,
        "weaknesses": weaknesses,
        "method": summary.get("method"),
        "confidence": summary.get("confidence"),
        "route": summary.get("route"),
        "complete": summary.get("complete"),
        "missing_evidence": summary.get("missing_evidence") or [],
        "next_stage": summary.get("next_stage"),
        "disagreement": disagreement,
        "drift": drift or None,
        "model": {"level": model.get("level"), "notes": model.get("notes"),
                  "reason": model.get("reason") or "", "name": model.get("model") or ""},
        "budget": (model.get("budget").as_dict() if model.get("budget") else None),
        "plan": (plan or {}).get("plan"),
        "plan_source": (plan or {}).get("source"),
        "evidence": evidence or {"tasks": [], "limits": [], "note": ""},
        "cached": cached,
    }


def _row(owner: str, assessment_id: str) -> dict | None:
    with db.db() as conn:
        row = conn.execute(
            "SELECT * FROM assessment_evaluations WHERE owner_key=? AND"
            " assessment_id=? AND evaluation_version=?",
            (owner, assessment_id, SCHEMA_VERSION)).fetchone()
    return dict(row) if row else None


def _stored(row: dict, plan: dict | None) -> dict:
    """A row read back as the same response its first submission returned."""
    try:
        engine_result = json.loads(row["engine_result"] or "{}")
        model_result = json.loads(row["model_result"] or "{}")
        disagreement = json.loads(row["disagreement"]) if row["disagreement"] else None
    except ValueError:
        engine_result, model_result, disagreement = {}, {}, None
    summary = engine_result.get("summary") or {}
    evidence = engine_result.get("evidence") or None
    model = {"level": model_result.get("level"),
             "notes": model_result.get("notes"),
             "reason": model_result.get("reason") or "",
             "model": row["model"] or "", "budget": None}
    skills, assessed, untested = _skills(summary, model["notes"])
    return _public(
        evaluation_id=row["id"], at=engine_result.get("at") or "",
        assessment_id=row["assessment_id"], owner=row["owner_key"],
        summary=summary, skills=skills, assessed=assessed, untested=untested,
        model=model, disagreement=disagreement, drift=row["drift"] or "",
        plan=plan, cached=True, evidence=evidence)


def _plan_for(owner: str, canonical: dict, audience: str, client,
              *, allow_model: bool = True) -> dict | None:
    """The plan for this evaluation: stored first, built free when re-read.

    A resubmission must not buy a second plan call for an evaluation that has
    already been answered - or, when the model was unavailable, keep asking.
    """
    stored = study_plan_ai.load(owner, canonical)
    if stored is not None:
        return {"plan": stored, "source": str(stored.get("source") or "deepseek")}
    if not allow_model:
        built = study_plan_ai.deterministic(canonical)
        return {"plan": built, "source": "deterministic"} if built else None
    try:
        return study_plan_ai.ensure(owner, canonical, audience=audience, client=client)
    except ApiError:
        return None


# ------------------------------------------------------------------ submit

def submit(owner: str, body: dict, *, audience: str = "adult", client=None) -> dict:
    """Validate the sitting, evaluate it, store the result and attach the plan."""
    if audience != "adult":
        raise ApiError(403, "not_available",
                       "The assessment evaluator is for adult accounts.")
    owner = _owner(owner)
    result = body.get("result")
    if not isinstance(result, dict):
        raise ApiError(400, "invalid_assessment",
                       "Send the completed assessment result.")
    at = str(result.get("at") or "").strip()
    if not at or len(at) > 40:
        raise ApiError(400, "invalid_assessment",
                       "The result has no timestamp to attach it to.")
    state, used = _state(body.get("answers"), body.get("writing"))
    if not used:
        raise ApiError(400, "invalid_evidence",
                       "Send the answers this result was marked from.")
    summary = engine.summary(state)
    canonical = _canonical(at, summary)
    assessment_id = study_plan_ai.assessment_id(canonical)
    evidence_hash = _hash(at, state)
    stored = _row(owner, assessment_id)
    if stored and stored["evidence_hash"] == evidence_hash:
        return _stored(stored, _plan_for(owner, canonical, audience, client,
                                         allow_model=False))

    drift = _drift(_claimed(result), summary)
    if summary.get("status") == "insufficient":
        # No model call and no band: the paper says so and the learner can
        # finish it. Storing it keeps a stale level from standing.
        model = {"level": None, "notes": None, "reason": "insufficient_evidence",
                 "model": "", "budget": None}
    else:
        model = _ask_model(owner, summary, state, client)

    mine = study_plan.normalize_band(summary.get("overall"))
    theirs = model.get("level")
    disagreement = None
    if mine and theirs and theirs != mine:
        disagreement = {"engine": mine, "model": theirs,
                        "resolution": "engine_kept", "at": iso()}
    skills, assessed, untested = _skills(summary, model.get("notes"))
    evidence = _evidence(state, summary)

    plan = None
    if mine:
        plan = _plan_for(owner, canonical, audience, client)

    evaluation_id = (stored or {}).get("id") or security.new_id("evs")
    now = iso()
    engine_result = json.dumps({"at": at, "summary": summary, "evidence": evidence},
                               ensure_ascii=False)
    model_result = json.dumps({"level": model.get("level"),
                               "notes": model.get("notes"),
                               "reason": model.get("reason") or ""},
                              ensure_ascii=False)
    budget = model.get("budget")
    with db.db() as conn:
        if stored:
            conn.execute(
                "UPDATE assessment_evaluations SET level=?, status=?,"
                " evidence_hash=?, engine_result=?, model_result=?, agreement=?,"
                " disagreement=?, drift=?, model=?, input_tokens=?, output_tokens=?,"
                " updated_at=? WHERE id=?",
                (summary.get("overall"), summary.get("status") or "provisional",
                 evidence_hash, engine_result, model_result,
                 0 if disagreement else 1,
                 json.dumps(disagreement, ensure_ascii=False) if disagreement else "",
                 drift, model.get("model") or "",
                 int(getattr(budget, "input_tokens", 0) or 0),
                 int(getattr(budget, "output_tokens", 0) or 0), now, evaluation_id))
        else:
            conn.execute(
                "INSERT INTO assessment_evaluations(id, owner_key, assessment_id,"
                " evaluation_version, level, status, evidence_hash, engine_result,"
                " model_result, agreement, disagreement, drift, model, input_tokens,"
                " output_tokens, created_at, updated_at)"
                " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (evaluation_id, owner, assessment_id, SCHEMA_VERSION,
                 summary.get("overall"), summary.get("status") or "provisional",
                 evidence_hash, engine_result, model_result,
                 0 if disagreement else 1,
                 json.dumps(disagreement, ensure_ascii=False) if disagreement else "",
                 drift, model.get("model") or "",
                 int(getattr(budget, "input_tokens", 0) or 0),
                 int(getattr(budget, "output_tokens", 0) or 0), now, now))
        db.audit(conn, None, "system", "ai.assessment_sitting", owner,
                 {"evaluation": evaluation_id, "assessment": assessment_id,
                  "level": summary.get("overall"), "status": summary.get("status"),
                  "agreement": not disagreement, "drift": bool(drift)})

    subject_type, subject_id = _subject(owner)
    usage.record(subject_type=subject_type, subject_id=subject_id,
                 mode="assessment", operation="evaluate_sitting",
                 success=bool(model.get("notes")),
                 error_code=model.get("reason") or "",
                 assessment_id=evaluation_id,
                 validity=str(summary.get("status") or ""),
                 schema_valid=bool(model.get("notes")), budget=budget)

    return _public(
        evaluation_id=evaluation_id, at=at, assessment_id=assessment_id,
        owner=owner, summary=summary, skills=skills, assessed=assessed,
        untested=untested, model=model, disagreement=disagreement, drift=drift,
        plan=plan, cached=False, evidence=evidence)
