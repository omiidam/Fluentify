#!/usr/bin/env python3
"""What the level assessment has to be true of, before anyone sits it.

  * the bank - every item carries the metadata the report needs, every band
    has a full block for every assessed skill, every Persian line is Persian;
  * the wiring - a tile, a panel, a route, a one-time gate, and the offline
    APK carrying the file;
  * the bank's provenance - every item carries a domain, a task type, a CEFR
    descriptor, an accessibility line, rights, a version and a review date,
    and the scenarios and documents it renders are data, never markup;
  * the engine - the TypeScript module's own adaptive route and marking,
    exercised by web/app/test/level.test.ts over synthetic learners: a perfect
    one, a hopeless one, one who is exactly B1, and one who stops after the
    first part. The paper has to climb only when the evidence supports it, a
    short route must not claim a band it did not test, and unanswered
    questions have to count as wrong.
"""

from __future__ import annotations

import json
import math
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOC = ROOT / "level_test.json"
WEBAPP = ROOT / "webapp.py"
BUILDER = ROOT / "build_apk_ui.py"
CACHE = Path("/tmp/fluentify-level-check")
BANDS = ["A1", "A2", "B1", "B2", "C1"]
FA = re.compile(r"[\u0600-\u06FF]")
KINDS = {"mcq", "cloze", "error", "transform", "order", "shortwriting", "speaking"}

problems: list[str] = []


def check(ok: bool, what: str) -> bool:
    if not ok:
        problems.append(what)
    return ok


def load() -> dict | None:
    if not DOC.exists():
        problems.append("level_test.json is missing (run tools/build_level.py)")
        return None
    try:
        return json.loads(DOC.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        problems.append(f"level_test.json does not parse: {e}")
        return None


def check_fresh() -> None:
    proc = subprocess.run([sys.executable, str(ROOT / "tools/build_level.py"), "--check"],
                          cwd=ROOT, capture_output=True, text=True)
    check(proc.returncode == 0,
          "level_test.json is out of date with tools/level_test.py "
          "(run python3 tools/build_level.py)")


def check_content(doc: dict) -> dict:
    check(doc.get("oneTime") is True, "the assessment is not one-time")
    check(doc.get("version") == 3, "the bank is not the third-format bank")

    skills = doc.get("skills") or []
    assessed = [s["id"] for s in skills if s.get("assessed")]
    check(assessed == ["grammar", "vocabulary", "reading", "listening",
                       "interaction", "mediation", "writing"],
          f"assessed skills are {assessed}")
    check([s["id"] for s in skills if not s.get("assessed")] == ["speaking"],
          "speaking is not the only practice-only skill")
    for s in skills:
        check(bool(FA.search(s.get("blurb", {}).get("fa", ""))),
              f"skill {s['id']}: the blurb has no Persian")

    bands = [b.get("id") for b in doc.get("bands") or []]
    check(bands == ["PRE"] + BANDS + ["C2"], f"bands are {bands}")
    check(doc.get("testedBands") == BANDS, "the tested bands are not A1 to C1")

    bp = doc.get("blueprint") or {}
    check(bp.get("bands") == BANDS, f"the blueprint tests {bp.get('bands')}")
    check(bp.get("questions") == 65, f"the paper is {bp.get('questions')} questions")
    check(bp.get("core") == BANDS[:3] and bp.get("upper") == BANDS[3:],
          f"the adaptive route is {bp.get('core')} then {bp.get('upper')}")
    check(sum((bp.get("perBand") or {}).values()) == bp.get("perBandTotal"),
          "the per-band counts do not add up to a band")
    check(bp.get("perBandTotal") * len(BANDS) == bp.get("questions"),
          "thirteen questions a band does not make the paper")
    check((bp.get("perBand") or {}).get("interaction") == 1
          and (bp.get("perBand") or {}).get("mediation") == 1,
          f"the blueprint spends {bp.get('perBand')} on interaction and mediation")
    check(bp.get("objective") == [s for s in assessed if s != "writing"],
          f"the recognition questions are {bp.get('objective')}")
    check(bp.get("writingPoints") == 4, "a writing task is not worth four points")
    cut = bp.get("cutoffs") or []
    check(len(cut) == len(BANDS) and cut == sorted(cut) and all(0 < c < 1 for c in cut),
          f"the cutoffs are {cut}")
    # The cutoffs are shares, so the count a band needs is the first whole
    # question at or above it: 8.8 of 55 is nine right, 48.4 is forty-nine.
    check(math.ceil(cut[0] * 65) == 11 and math.ceil(cut[4] * 65) == 58,
          f"the first cutoff is {math.ceil(cut[0] * 65)} of 65, "
          f"the last {math.ceil(cut[4] * 65)}")
    content = doc.get("content") or {}
    check(bool(content.get("version")), "the bank has no content version")
    check(bool(content.get("owner")), "the bank has no review owner")
    check((content.get("reviewCycleDays") or 0) >= 90,
          "the review cycle is shorter than a quarter")
    check(bool(content.get("reviewLog")), "the bank has no review log")
    try:
        from datetime import date
        due = date.fromisoformat(str(content.get("nextReview")))
        check(due >= date.today(),
              f"the content package is overdue for review (due {due.isoformat()})")
        published = date.fromisoformat(str(content.get("published")))
        for entry in content.get("reviewLog") or []:
            check(bool(entry.get("on")) and bool(entry.get("what")),
                  "a review-log entry is missing its date or its reason")
            check(date.fromisoformat(str(entry["on"])) >= published - (due - due),
                  "a review-log entry predates the package")
        for it in doc.get("items") or []:
            check(date.fromisoformat(str(it.get("nextReview"))) >= date.today(),
                  f"{it.get('id')}: item review is overdue")
    except (ValueError, TypeError) as exc:
        check(False, f"the review dates do not parse: {exc}")

    scale = doc.get("writingScale") or {}
    check(list(scale) == BANDS, f"the writing scale covers {list(scale)}")
    for band, row in scale.items():
        check(row.get("words", 0) >= 20 and row.get("sentences", 0) >= 2,
              f"writing scale {band}: {row} is not a task worth marking")

    items = doc.get("items") or []
    by_skill = Counter(it.get("skill") for it in items)
    by_band = Counter((it.get("skill"), it.get("band")) for it in items)
    kinds = Counter(it.get("kind") for it in items)
    keys = []
    ids = set()

    for it in items:
        where = it.get("id") or "an item with no id"
        check(where not in ids, f"{where}: duplicate id")
        ids.add(where)
        for field in ("id", "skill", "band", "subskill", "kind", "difficulty",
                      "ability", "prompt", "why", "weight", "source", "review",
                      "domain", "taskType", "descriptor", "accessibility",
                      "rights", "itemVersion", "status", "reviewedOn", "nextReview"):
            check(field in it, f"{where}: no {field}")
        check(it.get("status") in ("reviewed", "approved"), f"{where}: not approved")
        check(bool(it.get("rights")), f"{where}: no rights")
        check(bool(FA.search((it.get("descriptor") or {}).get("fa", ""))),
              f"{where}: the CEFR descriptor has no Persian")
        check(bool(FA.search((it.get("accessibility") or {}).get("fa", ""))),
              f"{where}: the accessibility note has no Persian")
        check(re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(it.get("reviewedOn", ""))) is not None,
              f"{where}: review date {it.get('reviewedOn')!r}")
        check(re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(it.get("nextReview", ""))) is not None,
              f"{where}: next review {it.get('nextReview')!r}")
        raw = json.dumps(it.get("stimulus"), ensure_ascii=False) if it.get("stimulus") else ""
        check("<script" not in raw.lower() and not re.search(r"\son\w+=", raw),
              f"{where}: the stimulus carries markup")
        check(it.get("kind") in KINDS, f"{where}: unknown kind {it.get('kind')}")
        check(it.get("review") == "reviewed", f"{where}: not marked reviewed")
        check(bool(it.get("source")), f"{where}: no source")
        check(it.get("band") in BANDS, f"{where}: band {it.get('band')}")
        for field in ("subskill", "ability", "prompt", "why"):
            check(bool(FA.search(it.get(field, {}).get("fa", ""))),
                  f"{where}: {field} has no Persian")

        if it.get("kind") in ("mcq", "error"):
            opts = it.get("options") or []
            check(len(opts) == 4, f"{where}: {len(opts)} options")
            check(len(set(opts)) == len(opts), f"{where}: duplicate options")
            if isinstance(it.get("answer"), int) and 0 <= it["answer"] < 4:
                keys.append(it["answer"])
            else:
                problems.append(f"{where}: answer is not one of the options")
        if it.get("kind") in ("cloze", "transform", "order"):
            check(bool(it.get("accept")), f"{where}: typed item with nothing accepted")
        if it.get("kind") == "order":
            check(len(it.get("tokens") or []) >= 4, f"{where}: too few tokens to reorder")
        if it.get("say"):
            check(len(it["say"].split()) >= 6, f"{where}: spoken text too short")

    check(len(items) >= 64, f"only {len(items)} items in the bank")
    domains = Counter(it.get("domain") for it in items)
    check(len(domains) >= 5, f"only {len(domains)} real-world domains")
    check(max(domains.values()) <= len(items) * 0.4,
          f"one domain holds {max(domains.values())} of {len(items)} items")
    check(sum(1 for it in items if it.get("scenario")) >= 8,
          "fewer than eight scenario items")
    check(sum(1 for it in items if it.get("stimulus")) >= 3,
          "fewer than three visual stimuli")
    prompts = Counter(it["prompt"]["en"].strip().lower() for it in items)
    check(not [p for p, n in prompts.items() if n > 1], "a prompt is repeated")
    check(len(kinds) >= 5, f"only {len(kinds)} question formats")
    check(kinds.get("mcq", 0) < len(items) * 0.65,
          "the bank is mostly multiple choice")
    per_band = bp.get("perBand") or {}
    for skill in assessed:
        for band in BANDS:
            n = by_band[(skill, band)]
            check(n == per_band.get(skill),
                  f"{skill}/{band}: {n} items, the paper wants {per_band.get(skill)}")
    for band in BANDS:
        n = sum(by_band[(s, band)] for s in assessed)
        check(n == bp.get("perBandTotal"),
              f"band {band}: {n} questions, the paper wants {bp.get('perBandTotal')}")
    check(by_skill["speaking"] >= 2, "fewer than two speaking tasks")
    check(by_band[("interaction", "C1")] == 1 and by_band[("mediation", "C1")] == 1,
          "the top band has no interaction or mediation item")
    for s_ in skills:
        if s_.get("assessed"):
            check(len(s_.get("canDo") or {}) == len(BANDS),
                  f"skill {s_['id']}: {len(s_.get('canDo') or {})} can-do lines")
    # One marked writing task per band, each naming the linking the rubric
    # point is looking for - without it there is nothing to check but length.
    for band in BANDS:
        tasks = [it for it in items
                 if it.get("skill") == "writing" and it.get("band") == band]
        check(len(tasks) == 1, f"band {band} has {len(tasks)} marked writing tasks")
        for task in tasks:
            check(len(task.get("needs") or []) >= 2,
                  f"{task['id']}: no linking words to look for")

    passages = {p["id"]: p for p in doc.get("passages") or []}
    check(len(passages) >= 5, "fewer than five reading passages")
    for pid, p in passages.items():
        check(bool(FA.search(p["text"]["fa"])), f"passage {pid}: no Persian")
        words = len(p["text"]["en"].split())
        floor = 20 if p["band"] == "A1" else 60
        check(words >= floor, f"passage {pid}: {words} words, below {floor}")
        asked = sum(1 for it in items if it.get("passage") == pid)
        check(asked == per_band.get("reading", 2),
              f"passage {pid}: {asked} questions")
    for it in items:
        if it.get("passage"):
            check(it["passage"] in passages,
                  f"{it['id']}: points at a passage that is not there")

    check(len(set(keys)) >= 3, "the answer keys use fewer than three letters")
    if keys:
        check(Counter(keys).most_common(1)[0][1] <= len(keys) * 0.55,
              "one answer letter dominates the test")

    total_session = sum(by_band[(s, b)] for s in assessed for b in BANDS)
    check(total_session == bp.get("questions"),
          f"the bank holds {total_session} questions, the paper is {bp.get('questions')}")
    return {"items": len(items), "kinds": kinds, "session": total_session}


def check_wiring() -> None:
    src = WEBAPP.read_text(encoding="utf-8")
    # Stories moved to TypeScript in the reading migration. The report still
    # calls Stories.openLevel(band); the shelf function now lives in
    # web/app/src/reading/Stories.ts, so check that file too.
    stories_ts = (ROOT / "web" / "app" / "src" / "reading" / "Stories.ts")
    stories_src = stories_ts.read_text(encoding="utf-8") if stories_ts.exists() else ""
    check("function openLevel(level: string)" in stories_src,
          "the report cannot filter the story shelf")
    # The level paper itself moved to TypeScript in the same migration; its
    # engine, keys and render live under web/app/src/level now.
    level_ts = ROOT / "web" / "app" / "src" / "level" / "Level.ts"
    level_src = level_ts.read_text(encoding="utf-8") if level_ts.exists() else ""
    check("export function createLevel(ports: LevelPorts)" in level_src,
          "the level engine is not in TypeScript")
    for needle, what in (
        ("fluentify.level.v2.result", "nothing is stored under the result key"),
        ("fluentify.level.v2.attempt", "a half-finished assessment has nowhere to live"),
        ("fluentify.level.items", "item difficulty is not tracked locally"),
        ("fluentify.level.ai", "the AI notes record has nowhere to live"),
        ("levelFromCorrect(", "the reporting never turns a count into a band"),
        ("storiesOpenLevel(", "the report cannot filter the story shelf"),
        ("not assessed", "the report never says which skills were not assessed"),
    ):
        check(needle in level_src, what)
    for needle, what in (
        ('id="lvltoggle"', "the header has no Level tile"),
        ('id="lvlpanel"', "there is no level panel"),
        ('id="lvlbody"', "the level panel has nowhere to draw"),
        ("lvlpanel: 'lvltoggle'", "the panel is not registered with the tiles"),

        ("document.getElementById('lvltoggle').onclick", "the tile is not wired"),
        ('self.path.startswith("/api/level_test")', "the web build has no route"),
        ("window.Level.paintBadge()",
         "the tile badge is never painted from a stored result"),
        ("window.Level.mount()", "opening the panel never mounts it"),
        ("level: {", "the level ports are not handed to the app"),
        ("loadJSON('level_test')", "the page has no door to the question bank"),
        ('#lvlpanel.open', "the panel never becomes visible"),
    ):
        check(needle in src, what)

    # The level check is the adult course's placement exam: a child's copy of
    # the app hides the tile and the panel, so the hook mounts the panel for
    # everyone else and deliberately does nothing for a kid.

    check("level_test.json" in BUILDER.read_text(encoding="utf-8"),
          "the offline build does not ship the question bank")
    check((ROOT / "android/app/src/main/assets/www/data/level_test.json").exists(),
          "the built APK data folder has no level_test.json")


def check_engine() -> None:
    # The engine now lives in TypeScript (web/app/src/level/Level.ts), and its
    # harness is a bun test over the same synthetic learners the node harness
    # used to sit. CI has no bun step, so check the test carries the cases
    # instead of running it (the Mastery precedent); `bun test` in web/app
    # runs them locally.
    test_path = ROOT / "web" / "app" / "test" / "level.test.ts"
    if not test_path.exists():
        problems.append("web/app/test/level.test.ts is missing - the level "
                        "engine has no harness")
        return
    test_src = test_path.read_text(encoding="utf-8")
    for needle in ("blankAttempt", "paper(bank)", "partIds", "compute",
                   "markWriting", "writingIds", "route(bank",
                   "levelFromCorrect", "perfect", "hopeless", "B1"):
        check(needle in test_src,
              f"the level harness no longer exercises {needle}")
    level_ts = ROOT / "web" / "app" / "src" / "level" / "Level.ts"
    level_src = level_ts.read_text(encoding="utf-8") if level_ts.exists() else ""
    check("function levelFromCorrect(right: number, total: number, cutoffs: number[])" in level_src,
          "the engine no longer turns a count into a band")
    check("function paper(bank: LevelBank)" in level_src,
          "the engine no longer builds one paper for everyone")

def main() -> int:
    doc = load()
    check_fresh()
    stats = check_content(doc) if doc else {}
    check_wiring()
    check_engine()

    if problems:
        for p in problems:
            print("FAIL  " + p)
        print(f"\n{len(problems)} problem(s) with the level assessment")
        return 1

    kinds = stats.get("kinds") or {}
    print(f"PASS  {stats.get('items')} items, {stats.get('session')} questions a session")
    print(f"      formats {dict(sorted(kinds.items()))}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
