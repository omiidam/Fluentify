"""DeepSeek's study plan: one compact call, strictly validated, never trusted.

The level check stays the only thing that decides a learner's level. This
module reads that finished result - the overall band and each measured skill -
and asks DeepSeek for one thing: in what order should this learner open the
sections the app already has. It never sees the paper, the answers or the
writing task, and it never returns prose.

Everything it answers is checked here before anything is stored:

* the assessment id, evaluation version and CEFR level must come back exactly
  as they were sent, so a model cannot move a learner's level;
* every section id must exist in the app's own registry, fit the level's
  difficulty ceiling, appear once, and leave the course last when chosen;
* the whole operation - instruction, evidence, catalog and answer - must fit
  the 500-token budget carried by ``PlanBudget``, one call, no retries.

Anything that fails any of those checks falls back to the deterministic
planner in ``study_plan``, which is also the answer when the provider is
unconfigured, rate limited, or times out. A learner always gets a plan; they
just do not always get a model-written one, and the plan says which it is.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass

from .. import db, security
from ..auth import ApiError, iso
from . import budget as token_budget
from . import prompts, provider, study_plan, usage

# One generation operation, everything included. The input estimate is the
# budget's own (conservative) preflight, and the total is checked again against
# the provider's reported usage after the call.
TOTAL_TOKENS = 500
INPUT_TOKENS = 360
OUTPUT_TOKENS = 120
EVALUATION_VERSION = prompts.PLAN_SCHEMA_VERSION

MIN_SECTIONS = 3
MAX_SECTIONS = 6

REQUIRED = ("assessment_id", "evaluation_version", "cefr_level", "plan_type",
            "section_ids")
PLAN_TYPE = "assessment_based"
TITLE = "Personalized Study Plan"
# Sections a scored plan must never contain: the paper itself is not a lesson,
# and the review queue belongs to a provisional plan.
EXCLUDED = ("lvlpanel", "rpanel")


class PlanRejected(Exception):
    """A model answer that failed validation. Never shown, never stored."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass
class PlanBudget(token_budget.InteractionBudget):
    """The 500-token operation: one call, and input plus output under the cap."""

    max_input: int = INPUT_TOKENS
    max_output: int = OUTPUT_TOKENS
    ceiling: int = INPUT_TOKENS
    max_total: int = TOTAL_TOKENS


# --------------------------------------------------------------- evidence

def _skills(result: dict) -> dict:
    """The measured skill bands, normalised, and nothing invented."""
    rows = result.get("skills") if isinstance(result, dict) else None
    out = {}
    if not isinstance(rows, dict):
        return out
    for name, row in rows.items():
        band = row.get("band") if isinstance(row, dict) else row
        level = study_plan.normalize_band(band)
        if level:
            out[str(name)[:12]] = level
    return out


def _shares(result: dict) -> dict:
    rows = result.get("skills") if isinstance(result, dict) else None
    out = {}
    if not isinstance(rows, dict):
        return out
    for name, row in rows.items():
        share = row.get("share") if isinstance(row, dict) else None
        if isinstance(share, (int, float)) and 0 <= share <= 100:
            out[str(name)[:12]] = int(share)
    return out


def level_of(result: dict) -> str | None:
    if not isinstance(result, dict):
        return None
    return study_plan.normalize_band(result.get("overall"))


def assessment_id(result: dict) -> str:
    """A stable name for the evaluation this plan consumed.

    The page stores one result record per attempt; its timestamp, level and
    measured skills are the identity of that evaluation. The id is derived
    here, so the server never has to trust an id the model or the page wrote.
    """
    payload = json.dumps([str(result.get("at") or ""), level_of(result),
                          _skills(result)], sort_keys=True, ensure_ascii=False)
    return "asm_" + hashlib.sha256(payload.encode("utf-8")).hexdigest()[:12]


def catalog(result: dict) -> list[dict]:
    """The sections this learner's level may be offered, from the registry."""
    level = level_of(result)
    if level is None:
        return []
    ceiling = study_plan.tier_ceiling(study_plan.RANK[level])
    out = []
    for section in study_plan.SECTIONS:
        if section["id"] in EXCLUDED or section.get("fallback_only"):
            continue
        if section["tier"] > ceiling:
            continue
        out.append(section)
    return out


def context_text(result: dict) -> str:
    """Only what the choice needs: level, measured skills, allowed ids.

    Titles are resolved from the registry in Python, so the model never has to
    echo them and a renamed section cannot come back misspelled.
    """
    level = level_of(result)
    payload = {
        "a": assessment_id(result),
        "v": EVALUATION_VERSION,
        "lvl": level,
        # How many ids the answer must hold, so the model does not pick a count.
        "n": study_plan.plan_size(study_plan.RANK[level]),
        "sk": _skills(result),
        "sh": _shares(result),
        # "id=skills" keeps the mapping in a few tokens: the observed failure was
        # the model answering with skill names ("grammar") instead of section ids.
        "cat": [section["id"] + "=" + "+".join(section["skills"] or ("course",))
                for section in catalog(result)],
    }
    return json.dumps(payload, separators=(",", ":"), ensure_ascii=False)


# --------------------------------------------------------------- validation

def _extract(text: str) -> dict:
    raw = str(text or "").strip()
    if raw.startswith("```"):
        raw = re.sub(r"^```[a-zA-Z]*\s*", "", raw)
        raw = re.sub(r"\s*```$", "", raw)
    start, end = raw.find("{"), raw.rfind("}")
    if start < 0 or end <= start:
        raise PlanRejected("no_json", "The plan answer held no JSON object.")
    try:
        data = json.loads(raw[start:end + 1])
    except ValueError:
        raise PlanRejected("bad_json", "The plan answer was not valid JSON.")
    if not isinstance(data, dict):
        raise PlanRejected("bad_json", "The plan answer was not a JSON object.")
    return data


def plan_from(ids: list[str], result: dict, *, source: str = "deepseek") -> dict:
    """The plan record the page stores, built from registry data only."""
    level = level_of(result)
    sections = []
    for sid in ids:
        known = study_plan.BY_ID[sid]
        sections.append({"id": known["id"], "title": known["title"]})
    plan = {
        "v": 2,
        "type": "assessment",
        "source": source,
        "title": TITLE,
        "action": "start",
        "level": level,
        "at": str(result.get("at") or ""),
        "assessment_id": assessment_id(result),
        "evaluation_version": EVALUATION_VERSION,
        "sections": sections,
    }
    plan["fingerprint"] = "|".join(
        ["assessment", level or ""] + [s["id"] for s in sections])
    return plan


def validate(raw: dict, result: dict, *, audience: str = "adult") -> dict:
    """Everything a model answer must be before it may be shown or stored."""
    if audience != "adult":
        raise PlanRejected("audience", "A plan is only generated for adult learners.")
    if level_of(result) is None:
        raise PlanRejected("no_level", "There is no completed assessment to plan from.")
    if not isinstance(raw, dict):
        raise PlanRejected("bad_json", "The plan answer was not a JSON object.")
    extra = sorted(set(raw) - set(REQUIRED))
    if extra:
        raise PlanRejected("extra_fields", "The answer carried fields it was not asked for.")
    missing = [name for name in REQUIRED if name not in raw]
    if missing:
        raise PlanRejected("missing_fields", "The answer was missing required fields.")
    if str(raw["assessment_id"]) != assessment_id(result):
        raise PlanRejected("assessment_mismatch", "The answer named a different assessment.")
    if str(raw["evaluation_version"]) != EVALUATION_VERSION:
        raise PlanRejected("version_mismatch", "The answer used a different evaluation version.")
    if study_plan.normalize_band(raw["cefr_level"]) != level_of(result):
        raise PlanRejected("level_changed", "The answer changed the learner's level.")
    if str(raw["plan_type"]) != PLAN_TYPE:
        raise PlanRejected("plan_type", "The answer was not an assessment-based plan.")

    ids = raw["section_ids"]
    if not isinstance(ids, list) or not all(isinstance(x, str) for x in ids):
        raise PlanRejected("sections", "section_ids must be a list of ids.")
    if not MIN_SECTIONS <= len(ids) <= MAX_SECTIONS:
        raise PlanRejected("sections", "The plan must hold three to six sections.")
    allowed = {section["id"] for section in catalog(result)}
    seen = set()
    for sid in ids:
        if sid not in allowed:
            raise PlanRejected("unknown_section", "The plan named a section it may not use.")
        if sid in seen:
            raise PlanRejected("duplicate", "The plan repeated a section.")
        seen.add(sid)
    if study_plan.PATH_ID in ids and ids[-1] != study_plan.PATH_ID:
        raise PlanRejected("order", "The course closes the plan when it is included.")
    return plan_from(ids, result)


# -------------------------------------------------------------- persistence

def _row_owner(owner: str) -> str:
    text = str(owner or "").strip()
    if not re.fullmatch(r"(user|device):[A-Za-z0-9_-]{1,64}", text):
        raise PlanRejected("owner", "No learner to attach the plan to.")
    return text


def load(owner: str, result: dict) -> dict | None:
    """The plan already given for exactly this evaluation, if there is one."""
    if level_of(result) is None:
        return None
    with db.db() as conn:
        row = conn.execute(
            "SELECT plan FROM study_plans WHERE owner_key=? AND assessment_id=?"
            " AND evaluation_version=? ORDER BY created_at DESC LIMIT 1",
            (_row_owner(owner), assessment_id(result), EVALUATION_VERSION)).fetchone()
    if not row:
        return None
    try:
        plan = json.loads(row["plan"])
    except ValueError:
        return None
    return plan if isinstance(plan, dict) and plan.get("sections") else None


def save_for(owner: str, result: dict, plan: dict, *, source: str, model: str = "",
             input_tokens: int = 0, output_tokens: int = 0) -> None:
    """Store a plan against the assessment it was built from."""
    now = iso()
    with db.db() as conn:
        conn.execute(
            "INSERT INTO study_plans(id, owner_key, assessment_id, evaluation_version,"
            " level, fingerprint, source, model, plan, input_tokens, output_tokens,"
            " created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)"
            " ON CONFLICT(owner_key, assessment_id, evaluation_version) DO UPDATE SET"
            " level=excluded.level, fingerprint=excluded.fingerprint,"
            " source=excluded.source, model=excluded.model, plan=excluded.plan,"
            " input_tokens=excluded.input_tokens, output_tokens=excluded.output_tokens,"
            " updated_at=excluded.updated_at",
            (security.new_id("plan"), _row_owner(owner), assessment_id(result),
             EVALUATION_VERSION, str(plan.get("level") or level_of(result) or ""),
             str(plan.get("fingerprint") or ""), source, model[:60],
             json.dumps(plan, ensure_ascii=False), int(input_tokens),
             int(output_tokens), now, now))


# ------------------------------------------------------------------- answer

def deterministic(result: dict) -> dict | None:
    """The planner that needs no model: same result, same ordered sections."""
    plan = study_plan.build(result)
    if plan is None:
        return None
    plan["assessment_id"] = assessment_id(result)
    plan["evaluation_version"] = EVALUATION_VERSION
    return plan


def _fallback(result: dict, reason: str, *, budget=None) -> dict:
    plan = deterministic(result) or {"plan": None}
    return {"plan": plan if isinstance(plan, dict) and plan.get("sections") else None,
            "source": "deterministic", "reason": reason,
            "assessment_id": assessment_id(result),
            "evaluation_version": EVALUATION_VERSION,
            "budget": budget.as_dict() if budget is not None else None}


def ensure(owner: str, result: dict, *, audience: str = "adult", client=None) -> dict:
    """The plan for this learner and result, from the store or the model.

    Reuse comes first: a stored plan for exactly this evaluation is cheaper,
    stable and what the Home card already showed. Only a new evaluation asks
    the model, and only once - a second request for the same one is answered
    from the row the first wrote.
    """
    if level_of(result) is None:
        return {"plan": None, "source": "none", "reason": "no_assessment",
                "assessment_id": "", "evaluation_version": EVALUATION_VERSION}
    owner_key = _row_owner(owner)
    stored = load(owner_key, result)
    if stored is not None:
        return {"plan": stored, "source": str(stored.get("source") or "deepseek"),
                "reason": "", "reused": True,
                "assessment_id": assessment_id(result),
                "evaluation_version": EVALUATION_VERSION}
    if audience != "adult":
        return _fallback(result, "audience")
    # The seam is the client, not the global adapter: a caller may pass an
    # adapter, a test double or nothing at all, and "configured" is that
    # client's business.
    client = client or provider.provider
    if not getattr(client, "configured", False):
        return _fallback(result, "not_configured")
    try:
        usage.check_budget(owner_key)
    except ApiError as exc:
        return _fallback(result, exc.code if hasattr(exc, "code") else "rate_limited")
    budget = PlanBudget()
    messages = prompts.plan_messages(context_text(result))
    if not budget.can_call(messages, prompts.MAX_OUTPUT["plan"]):
        budget.stop("input_budget")
        usage.record(subject_type="device" if owner_key.startswith("device:")
                     else "user", subject_id=owner_key, mode="study_plan",
                     operation="generate_plan", success=False,
                     error_code="input_budget", schema_valid=False, budget=budget)
        return _fallback(result, "input_budget", budget=budget)
    try:
        # No chain of thought: on a 500-token operation the 120 output tokens
        # are the answer, not the model reasoning towards it.
        completion = budget.complete(client, messages,
                                     max_tokens=prompts.MAX_OUTPUT["plan"],
                                     temperature=0.0, json_mode=True,
                                     no_thinking=True)
    except token_budget.BudgetError as exc:
        usage.record(subject_type="user", subject_id=owner_key, mode="study_plan",
                     operation="generate_plan", success=False, error_code=exc.code,
                     schema_valid=False, budget=budget)
        return _fallback(result, exc.code, budget=budget)
    except provider.LlmError as exc:
        usage.record(subject_type="user", subject_id=owner_key, mode="study_plan",
                     operation="generate_plan", success=False, error_code=exc.code,
                     schema_valid=False, budget=budget)
        return _fallback(result, exc.code, budget=budget)
    try:
        plan = validate(_extract(completion.text), result, audience=audience)
    except PlanRejected as exc:
        budget.stop("invalid_plan:" + exc.code)
        usage.record(subject_type="user", subject_id=owner_key, mode="study_plan",
                     operation="generate_plan", completion=completion,
                     success=False, error_code=exc.code, schema_valid=False,
                     budget=budget)
        return _fallback(result, exc.code, budget=budget)
    plan["created"] = iso()
    save_for(owner_key, result, plan, source="deepseek", model=completion.model,
             input_tokens=budget.input_tokens, output_tokens=budget.output_tokens)
    usage.record(subject_type="user", subject_id=owner_key, mode="study_plan",
                 operation="generate_plan", completion=completion, schema_valid=True,
                 budget=budget)
    return {"plan": plan, "source": "deepseek", "reason": "",
            "assessment_id": assessment_id(result),
            "evaluation_version": EVALUATION_VERSION,
            "budget": budget.as_dict()}
