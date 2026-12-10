"""The personalized study plan: deterministic, from the level check only.

A plan is not a curriculum. It is the ordered answer to "what should this
learner open next", and it is derived from the same result the level check
already wrote - the per-skill bands and the share of each bank answered - not
from a model, a profile guess or the CEFR level alone. Two learners at B1 with
different holes in their English get different plans; that is the whole point.

Everything here is pure: no database, no clock beyond the timestamp the
assessment carries, no network. `web/app/src/home/studyPlan.ts` is the same algorithm for
the offline page, and `tests/test_study_plan.py` runs both over the same six
profiles and fails if they disagree, because the plan a learner sees must not
depend on which copy of the app answered.

The registry is the app's own adult sections and nothing else. A section is
offered only when it exists, and only when there is measured evidence behind
it: recommending Books to a learner who never read a passage would be a guess
wearing a chart.
"""

from __future__ import annotations

import json

BANDS = ("PRE", "A1", "A2", "B1", "B2", "C1", "C2")
RANK = {band: i for i, band in enumerate(BANDS)}

# The adult sections, by the panel id the page already routes on. `tier` is how
# much English the section assumes: 0 is core practice, 1 adds connected text
# or production, 2 is for a learner who can already read at length.
SECTIONS = (
    {"id": "gpanel", "title": "Grammar", "skills": ("grammar",), "tier": 0},
    {"id": "vpanel", "title": "Vocabulary", "skills": ("vocabulary",), "tier": 0},
    {"id": "rdpanel", "title": "Reading strategies", "skills": ("reading",), "tier": 0},
    {"id": "lpanel", "title": "Listening", "skills": ("listening",), "tier": 0},
    {"id": "dpanel", "title": "Today's English", "skills": ("vocabulary", "listening"), "tier": 0},
    {"id": "stpanel", "title": "Mini stories", "skills": ("reading",), "tier": 1},
    {"id": "fpanel", "title": "Sentences", "skills": ("grammar", "writing"), "tier": 1},
    {"id": "phpanel", "title": "Sounds", "skills": ("listening",), "tier": 1},
    {"id": "bpanel", "title": "Books", "skills": ("reading", "vocabulary"), "tier": 2},
    {"id": "pathpanel", "title": "Learning path", "skills": (), "tier": 0},
    # Not a lesson: the assessment itself, which an unfinished attempt offers
    # to continue and a fallback plan never pretends to replace.
    {"id": "lvlpanel", "title": "Level check", "skills": (), "tier": 0},
    # The review queue is not a lesson a level check can rank: its items are the
    # words the learner saved. It belongs to a provisional plan, never a scored one.
    {"id": "rpanel", "title": "Review", "skills": (), "tier": 0, "fallback_only": True},
)
BY_ID = {section["id"]: section for section in SECTIONS}
PATH_ID = "pathpanel"

# How many sections a plan holds. A learner at Pre-A1 or A1 is given three:
# enough to make a week, few enough to finish. The ceiling rises with the level
# because a B2 reader can hold more open at once - not because six is a number
# anyone chose for them.
def plan_size(level_rank: int) -> int:
    if level_rank <= 1:
        return 3
    if level_rank == 2:
        return 4
    if level_rank <= 4:
        return 5
    return 6


def tier_ceiling(level_rank: int) -> int:
    """The hardest tier this level is offered. Books open at B2."""
    if level_rank <= 1:
        return 0
    if level_rank >= 4:
        return 2
    return 1


def normalize_band(band) -> str | None:
    """'Pre-A1' and 'pre' are the same rung; anything else is not a level."""
    if band is None:
        return None
    text = str(band).strip().upper().replace("-", "").replace("_", "")
    if text in ("PRE", "PREA1"):
        return "PRE"
    return text if text in RANK else None


def deficit(skill: str, row: dict | None, level_rank: int) -> float | None:
    """How far behind this skill is, in a sortable number.

    Two bands behind the overall level is a bigger hole than a low share at the
    level itself, so the band carries the weight and the share breaks the tie.
    A skill at or above the overall band has no deficit: a learner is not
    behind in something they do as well as everything else.
    """
    if not isinstance(row, dict):
        return None
    band = normalize_band(row.get("band"))
    if band is None:
        return None
    gap = level_rank - RANK[band]
    if gap < 0:
        gap = 0
    share = row.get("share")
    short = 0.0
    if isinstance(share, (int, float)) and share < 100:
        short = float(100 - share)
    return gap * 2.0 + short / 50.0


def score_sections(result: dict) -> list[dict]:
    """Every offerable section with the deficit behind it, strongest first."""
    level = normalize_band(result.get("overall"))
    if level is None:
        return []
    level_rank = RANK[level]
    ceiling = tier_ceiling(level_rank)
    skills = result.get("skills") or {}
    measured = {}
    if isinstance(skills, dict):
        for name, row in skills.items():
            value = deficit(name, row, level_rank)
            if value is not None:
                measured[name] = value
    out = []
    for order, section in enumerate(SECTIONS):
        if section["id"] in (PATH_ID, "lvlpanel") or section.get("fallback_only"):
            continue
        if section["tier"] > ceiling:
            continue
        behind = [measured[name] for name in section["skills"] if name in measured]
        if not behind:
            continue
        out.append({"section": section, "score": max(behind), "order": order})
    out.sort(key=lambda row: (-row["score"], row["order"]))
    return out


def assemble(result: dict | None) -> dict | None:
    """The ordered sections for one assessment result, or None without a level.

    None is not an error: an unassessed learner has no evidence, and inventing
    a plan for them would be inventing their level too.
    """
    if not isinstance(result, dict):
        return None
    level = normalize_band(result.get("overall"))
    if level is None:
        return None
    size = plan_size(RANK[level])
    scored = score_sections(result)
    chosen = [row["section"] for row in scored[:max(0, size - 1)]]
    # The course is the spine of every plan: it is the one section that already
    # sits at the learner's CEFR level, so it closes the list for everybody.
    chosen.append(BY_ID[PATH_ID])
    return {
        "v": 2,
        "type": "assessment",
        "source": "assessment",
        "title": "Personalized Study Plan",
        "action": "start",
        "level": level,
        "at": str(result.get("at") or ""),
        "sections": [{"id": s["id"], "title": s["title"]} for s in chosen],
    }


def fingerprint(result: dict) -> str:
    """What the plan is *about*: the level and the holes it orders.

    A retake that finds the same holes produces the same fingerprint, so Home
    keeps the saved plan instead of rewriting an identical one; a retake that
    moves a skill moves the fingerprint.
    """
    plan = assemble(result)
    if not plan:
        return ""
    return "|".join([plan["type"], plan["level"]]
                    + [s["id"] for s in plan["sections"]])


def build(result: dict | None) -> dict | None:
    """The plan for one assessment result, fingerprint included."""
    plan = assemble(result)
    if plan is None:
        return None
    plan["fingerprint"] = fingerprint(result)
    return plan


# The provisional plans. A learner with no usable result still deserves
# somewhere to start; which plan they get is decided from what the app already
# knows about them, and every one of them is labelled provisional. None of them
# prints a CEFR level, because none of them measured one.
FALLBACK_TITLES = {
    "beginner": "Your Starter Study Plan",
    "declared": "Your Starter Study Plan",
    "returning": "Your Learning Path",
    "unavailable": "Your Learning Path",
    "incomplete": "Your Learning Path",
}

# What a declared level is walked in: the sections a learner at that band should
# meet first, before the course closes the list. A self-declared B2 is told to
# read at length and to work on production; an A1 is told to start with words.
DECLARED_ORDER = {
    "PRE": ("vpanel", "gpanel", "fpanel", "lpanel"),
    "A1": ("vpanel", "gpanel", "fpanel", "lpanel"),
    "A2": ("vpanel", "gpanel", "lpanel", "rdpanel", "fpanel"),
    "B1": ("gpanel", "rdpanel", "lpanel", "fpanel", "vpanel", "stpanel"),
    "B2": ("rdpanel", "bpanel", "fpanel", "stpanel", "gpanel", "vpanel"),
    "C1": ("rdpanel", "bpanel", "stpanel", "fpanel", "gpanel", "phpanel"),
    "C2": ("rdpanel", "bpanel", "stpanel", "fpanel", "gpanel", "phpanel"),
}
LADDER = ("vpanel", "gpanel", "lpanel", "rdpanel", "fpanel", "stpanel",
          "phpanel", "bpanel")

SKILL_SECTION = {"grammar": "gpanel", "vocabulary": "vpanel",
                 "reading": "rdpanel", "listening": "lpanel",
                 "writing": "fpanel"}


def has_history(history) -> bool:
    if not isinstance(history, dict):
        return False
    return bool(history.get("resume") or int(history.get("lessons") or 0) > 0
                or (history.get("skills") or {}))


def classify(context: dict | None) -> str:
    """What kind of learner this is, from stored state and nothing else."""
    ctx = context if isinstance(context, dict) else {}
    result = ctx.get("result")
    if isinstance(result, dict) and normalize_band(result.get("overall")):
        return "assessment"
    if ctx.get("unavailable"):
        return "unavailable"
    if ctx.get("incomplete"):
        return "incomplete"
    if normalize_band(ctx.get("declared")):
        return "declared"
    if has_history(ctx.get("history")):
        return "returning"
    return "beginner"


def declared_sections(level: str) -> list[dict]:
    """Sections that suit a band the learner chose for themselves."""
    rank = RANK[level]
    ceiling = tier_ceiling(rank)
    count = max(1, plan_size(rank) - 1)
    out = []
    for sid in DECLARED_ORDER.get(level, LADDER):
        section = BY_ID[sid]
        if section["tier"] > ceiling:
            continue
        out.append(section)
        if len(out) >= count:
            break
    return out


def weakest_section(skills) -> dict | None:
    """The skill a *previous* result named as weakest.

    An old band is evidence of what was hard then; it is never presented as the
    learner's level now, and an unreadable band is skipped rather than guessed.
    """
    best = None
    if not isinstance(skills, dict):
        return None
    for name, band in skills.items():
        sid = SKILL_SECTION.get(name)
        key = normalize_band(band)
        if not sid or key is None:
            continue
        order = (RANK[key], name)
        if best is None or order < best[0]:
            best = (order, sid)
    return BY_ID[best[1]] if best else None


def fallback(context: dict | None) -> dict | None:
    """The provisional plan for a learner with no usable assessment."""
    kind = classify(context)
    if kind == "assessment":
        return None
    ctx = context if isinstance(context, dict) else {}
    history = ctx.get("history") if isinstance(ctx.get("history"), dict) else {}
    chosen: list[dict]
    if kind == "incomplete":
        # The paper is half-written: the honest next step is finishing it, not a
        # plan built from the answers that are missing.
        chosen = [BY_ID["lvlpanel"]]
    elif kind == "beginner":
        # Words, then the grammar that holds a sentence together, then the
        # sentences themselves. Three, because a beginner finishes three.
        chosen = [BY_ID["vpanel"], BY_ID["gpanel"], BY_ID["fpanel"]]
    elif kind == "declared":
        chosen = declared_sections(normalize_band(ctx.get("declared")))
        chosen.append(BY_ID[PATH_ID])
    else:
        # Returning, or a result that cannot be read: pick up the course they
        # were on, the skill a past result found hard, and the review their own
        # saved words feed.
        chosen = []
        if history.get("resume") or int(history.get("lessons") or 0) > 0:
            chosen.append(BY_ID[PATH_ID])
        weak = weakest_section(history.get("skills"))
        if weak:
            chosen.append(weak)
        chosen.append(BY_ID["rpanel"])

    seen = set()
    sections = []
    for section in chosen:
        if section["id"] in seen:
            continue
        seen.add(section["id"])
        sections.append(section)

    plan = {
        "v": 2,
        "type": "fallback",
        "source": kind,
        "title": FALLBACK_TITLES.get(kind, "Your Learning Path"),
        "action": "continue" if kind == "incomplete" else "start",
        "level": None,
        "at": "",
        "sections": [{"id": s["id"], "title": s["title"]} for s in sections],
    }
    plan["fingerprint"] = "|".join(
        ["fallback", kind, normalize_band(ctx.get("declared")) or ""]
        + [s["id"] for s in sections])
    return plan


def prepare(result: dict | None, existing: dict | None = None, user: str = "",
            context: dict | None = None) -> tuple[dict | None, bool]:
    """The plan to show, and whether it had to be (re)written.

    An untouched result keeps its saved plan and its creation date, so the date
    on the card means what it says. A different fingerprint - a new level, the
    same level with different weaknesses, or an assessment that replaces a
    provisional plan - replaces it.
    """
    ctx = dict(context or {})
    if result is not None:
        ctx["result"] = result
    kind = classify(ctx)
    fresh = build(result) if kind == "assessment" else fallback(ctx)
    if fresh is None:
        return None, False
    fresh["user"] = str(user or "")
    clean = coerce(existing)
    if clean and clean.get("user") == fresh["user"] \
            and clean.get("fingerprint") == fresh["fingerprint"]:
        return clean, False
    fresh["created"] = ""
    return fresh, True


def coerce(raw) -> dict | None:
    """A saved plan, checked against the registry.

    Storage and the sync layer both hand back whatever was written there. A
    section id this build does not have is dropped rather than rendered, so an
    old plan cannot open a panel that no longer exists - and a plan with no
    section left is not a plan.
    """
    if not isinstance(raw, dict):
        return None
    kind = "fallback" if raw.get("type") == "fallback" else "assessment"
    level = normalize_band(raw.get("level")) if kind == "assessment" else None
    if kind == "assessment" and level is None:
        return None
    sections = []
    seen = set()
    for item in raw.get("sections") or []:
        if not isinstance(item, dict):
            continue
        known = BY_ID.get(str(item.get("id") or ""))
        if not known or known["id"] in seen:
            continue
        seen.add(known["id"])
        sections.append({"id": known["id"], "title": known["title"]})
    if not sections:
        return None
    return {
        "v": 2,
        "type": kind,
        "source": str(raw.get("source") or kind),
        "title": str(raw.get("title") or ""),
        "action": "continue" if raw.get("action") == "continue" else "start",
        "level": level,
        "at": str(raw.get("at") or ""),
        "created": str(raw.get("created") or ""),
        "user": str(raw.get("user") or ""),
        "sections": sections,
        "fingerprint": str(raw.get("fingerprint") or ""),
    }


def dump(plan: dict | None) -> str:
    """The record as the page stores it: one JSON string, no surprises."""
    return json.dumps(plan or {}, ensure_ascii=False, sort_keys=True)
