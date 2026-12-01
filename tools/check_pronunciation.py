#!/usr/bin/env python3
"""Is the pronunciation studio a course, and is it actually wired up?

    python3 tools/check_pronunciation.py

The promise is structural, so the checks are structural:

  * every sound, contrast and lesson has an id someone can point at, and the
    ids do not repeat;
  * every lesson names only sounds and a contrast that exist, sits in exactly
    one roadmap phase, and carries the nine parts of the lesson template -
    notice, perceive with a reason per item, a production ladder, prosody,
    a real-life use, self-check and homework;
  * the placement test's answer keys are in range and its bands cover every
    score exactly once;
  * minimal pairs are two different real spellings with an IPA form on each
    side, so a "pair" cannot be the same word twice;
  * the page has the stage element, the module, the open hook, the close hook
    and the route, and none of the old rail markup or old heading is left;
  * the offline bundle carries pronunciation.json and the built page contains
    the module, because a panel that only exists online is half a feature.

This is a static and data check. It does not press a button or hear the device
voice; that part of the report is the browser check, and is not claimed here.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "webapp.py"
DATA = ROOT / "pronunciation.json"
BUILDER = ROOT / "build_apk_ui.py"
BUILT = ROOT / "android/app/src/main/assets/www/index.html"
APK_DATA = ROOT / "android/app/src/main/assets/www/data/pronunciation.json"

ORDER = ["preA1", "A1", "A2", "B1", "B2", "C1", "C2"]

FAILURES: list[str] = []
CHECKS = 0


def check(name: str, ok: bool, detail: str = "") -> None:
    global CHECKS
    CHECKS += 1
    if not ok:
        FAILURES.append(f"{name}{': ' + detail if detail else ''}")


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def main() -> int:
    if not DATA.exists():
        print("FAIL 1 problem(s) in the pronunciation studio")
        print("  FAIL  pronunciation.json is missing")
        return 1
    d = json.loads(read(DATA))

    # ---- sounds -------------------------------------------------------
    sounds = d.get("sounds") or []
    sids = [s.get("id") for s in sounds]
    check("sounds present", len(sounds) >= 30, f"{len(sounds)} sounds")
    check("sound ids unique", len(sids) == len(set(sids)), "duplicate id")
    for s in sounds:
        tag = s.get("id", "?")
        check(f"{tag} level", s.get("level") in ORDER, str(s.get("level")))
        check(f"{tag} type", s.get("type") in ("consonant", "vowel"), str(s.get("type")))
        for key in ("ipa", "keyword", "respelling"):
            check(f"{tag} {key}", bool(str(s.get(key, "")).strip()))
        for key in ("mouth_en", "mouth_fa", "l1_en", "l1_fa"):
            check(f"{tag} {key}", bool(str(s.get(key, "")).strip()))
        ex = s.get("examples") or []
        check(f"{tag} examples", len(ex) >= 3, f"{len(ex)} examples")
        for e in ex:
            check(f"{tag} example word", bool(str(e.get("word", "")).strip()))
            check(f"{tag} example ipa", str(e.get("ipa", "")).startswith("/"),
                  f"{e.get('word')} has no /transcription/")
    by_id = {s["id"]: s for s in sounds if s.get("id")}

    # ---- levels -------------------------------------------------------
    levels = d.get("levels") or []
    check("levels complete", [lv.get("id") for lv in levels] == ORDER,
          str([lv.get("id") for lv in levels]))
    for lv in levels:
        for key in ("label", "title", "scope"):
            check(f"level {lv.get('id')} {key}", bool(str(lv.get(key, "")).strip()))
        check(f"level {lv.get('id')} lessons counted", isinstance(lv.get("lessons"), int))

    # ---- placement ----------------------------------------------------
    pl = d.get("placement") or {}
    items = pl.get("items") or []
    check("placement length", 5 <= len(items) <= 10, f"{len(items)} items")
    for i, it in enumerate(items):
        tag = it.get("id") or f"item {i + 1}"
        opts = it.get("options") or []
        check(f"{tag} options", len(opts) >= 2, f"{len(opts)} options")
        check(f"{tag} answer in range", isinstance(it.get("answer"), int)
              and 0 <= it["answer"] < len(opts), str(it.get("answer")))
        check(f"{tag} reason", bool(str(it.get("why", "")).strip()))
        check(f"{tag} prompt", bool(str(it.get("prompt", "")).strip()))
    bands = pl.get("bands") or []
    covered = []
    for b in bands:
        check(f"band {b.get('level')} level", b.get("level") in ORDER, str(b.get("level")))
        lo, hi = b.get("min"), b.get("max")
        check("band range", isinstance(lo, int) and isinstance(hi, int) and lo <= hi,
              str(b))
        if isinstance(lo, int) and isinstance(hi, int):
            covered.extend(range(lo, hi + 1))
    check("placement bands cover every score once",
          sorted(covered) == list(range(len(items))), str(sorted(covered)))

    # ---- contrasts ----------------------------------------------------
    contrasts = d.get("contrasts") or []
    cids = [c.get("id") for c in contrasts]
    check("contrasts present", len(contrasts) >= 10, f"{len(contrasts)} contrasts")
    check("contrast ids unique", len(cids) == len(set(cids)), "duplicate id")
    for c in contrasts:
        tag = c.get("id", "?")
        check(f"{tag} level", c.get("level") in ORDER, str(c.get("level")))
        check(f"{tag} side a", c.get("a") in by_id, str(c.get("a")))
        check(f"{tag} side b", c.get("b") in by_id, str(c.get("b")))
        check(f"{tag} sides differ", c.get("a") != c.get("b"), "same sound on both sides")
        for key in ("why", "title"):
            check(f"{tag} {key}", bool((c.get(key) or {}).get("en")))
        check(f"{tag} persian why", bool((c.get("why") or {}).get("fa")))
        pairs = c.get("pairs") or []
        check(f"{tag} pairs", len(pairs) >= 5, f"{len(pairs)} pairs")
        for p in pairs:
            wa, wb = str(p.get("a", "")).strip(), str(p.get("b", "")).strip()
            check(f"{tag} pair words", bool(wa) and bool(wb) and wa.lower() != wb.lower(),
                  f"{wa}/{wb}")
            check(f"{tag} pair ipa", str(p.get("ia", "")).startswith("/")
                  and str(p.get("ib", "")).startswith("/"), f"{wa}/{wb}")
        check(f"{tag} sentences", len(c.get("sentences") or []) >= 3,
              f"{len(c.get('sentences') or [])} sentences")
    contrast_ids = {c["id"] for c in contrasts if c.get("id")}

    # ---- roadmap and lessons ------------------------------------------
    lessons = d.get("lessons") or []
    lids = [l.get("id") for l in lessons]
    check("lessons present", len(lessons) >= 15, f"{len(lessons)} lessons")
    check("lesson ids unique", len(lids) == len(set(lids)), "duplicate id")
    check("every level taught", {l.get("level") for l in lessons} == set(ORDER),
          str({l.get("level") for l in lessons}))

    counts: dict[str, int] = {}
    for l in lessons:
        counts[l["level"]] = counts.get(l["level"], 0) + 1
    for lv in levels:
        check(f"level {lv['id']} lesson count", lv.get("lessons") == counts.get(lv["id"], 0),
              f"json says {lv.get('lessons')}, {counts.get(lv.get('id'), 0)} lessons")

    roadmap = d.get("roadmap") or []
    check("roadmap phases", len(roadmap) >= 5, f"{len(roadmap)} phases")
    seen: list[str] = []
    for phase in roadmap:
        tag = f"phase {phase.get('phase')}"
        check(f"{tag} goal", bool(str(phase.get("goal", "")).strip()))
        check(f"{tag} checkpoint", bool(str(phase.get("checkpoint", "")).strip()))
        check(f"{tag} title", bool((phase.get("title") or {}).get("en"))
              and bool((phase.get("title") or {}).get("fa")))
        check(f"{tag} levels", all(x in ORDER for x in (phase.get("levels") or [])),
              str(phase.get("levels")))
        seen.extend(phase.get("lessons") or [])
    check("roadmap covers every lesson once", sorted(seen) == sorted(lids),
          f"roadmap {len(seen)}, lessons {len(lids)}")

    for l in lessons:
        tag = l.get("id", "?")
        check(f"{tag} level", l.get("level") in ORDER, str(l.get("level")))
        check(f"{tag} title", bool((l.get("title") or {}).get("en"))
              and bool((l.get("title") or {}).get("fa")))
        check(f"{tag} goal", bool(str(l.get("goal", "")).strip()))
        check(f"{tag} notice", bool((l.get("notice") or {}).get("en"))
              and bool((l.get("notice") or {}).get("fa")))
        check(f"{tag} minutes", isinstance(l.get("minutes"), int) and l["minutes"] > 0)
        check(f"{tag} phase", l.get("phase") in {p.get("phase") for p in roadmap},
              str(l.get("phase")))
        phase = next((p for p in roadmap if p.get("phase") == l.get("phase")), None)
        if phase:
            check(f"{tag} listed in its phase", tag in (phase.get("lessons") or []))
        check(f"{tag} sounds resolve", all(s in by_id for s in (l.get("sounds") or [])),
              str([s for s in (l.get("sounds") or []) if s not in by_id]))
        if l.get("contrast"):
            check(f"{tag} contrast resolves", l["contrast"] in contrast_ids, str(l["contrast"]))
        per = l.get("perceive") or []
        check(f"{tag} perception items", len(per) >= 3, f"{len(per)} items")
        for it in per:
            opts = it.get("options") or []
            check(f"{tag} item answer", isinstance(it.get("answer"), int)
                  and 0 <= it["answer"] < len(opts), str(it.get("answer")))
            check(f"{tag} item reason", bool(str(it.get("why", "")).strip()))
            check(f"{tag} item question", bool(str(it.get("q", "")).strip()))
        prod = l.get("produce") or []
        check(f"{tag} production ladder", len(prod) >= 3, f"{len(prod)} stages")
        for st in prod:
            check(f"{tag} ladder stage", bool(st.get("stage"))
                  and len(st.get("items") or []) >= 2)
        check(f"{tag} prosody", len((l.get("prosody") or {}).get("items") or []) >= 1)
        check(f"{tag} use", bool((l.get("use") or {}).get("prompt"))
              and bool((l.get("use") or {}).get("en")))
        check(f"{tag} self check", len(l.get("selfCheck") or []) >= 3)
        check(f"{tag} homework", bool(str(l.get("homework", "")).strip()))

    # ---- variety, L1, resources --------------------------------------
    check("one variety named", bool((d.get("variety") or {}).get("name")))
    check("L1 named", bool((d.get("l1") or {}).get("name")))
    res = d.get("resources") or []
    check("resources", len(res) >= 5, f"{len(res)} links")
    for r in res:
        check(f"resource {r.get('name', '?')}", str(r.get("url", "")).startswith("https://"))
        check(f"resource {r.get('name', '?')} use", bool(str(r.get("why", "")).strip()))

    # ---- the page -----------------------------------------------------
    src = read(SRC)
    check("stage element", src.count('id="phstage"') == 1, "phstage appears once")
    check("old rail markup gone", 'id="phrail"' not in src and 'id="phview"' not in src)
    check("old heading gone", "The sounds that make English fluent" not in src)
    check("module defined", "const Pronunciation = (() => {" in src)
    check("module exposes views", re.search(
        r"return \{open, closed, home: paintHome, lesson: paintLesson, chart: paintChart,", src)
        is not None)
    check("thin loader", re.search(
        r"async function loadPhonetics\(\) \{\s*\n\s*await Pronunciation\.open\(\);", src)
        is not None, "loadPhonetics must await Pronunciation.open()")
    check("boot registers loader", "loadAllSections" in src and "loadPhonetics" in src)
    check("open hook", re.search(
        r"phpanel: \(\) => \{ if \(!Experience\.kids\(\) &&", src) is not None)
    check("close hook", "Panels.onClose('phpanel'" in src)
    check("route", 'startswith("/api/pronunciation")' in src
          and '(ROOT / "pronunciation.json")' in src)
    check("spaced schedule shipped", "const SPACING = [1, 3, 7, 14, 30];" in src)
    check("clip has no bare http", "http://" not in read(DATA))
    # A drill needs a run: paintDrill reads drillRun.cid, so a card that calls
    # it directly throws before the first round renders. This shipped once.
    check("drills start a run", "paintDrill(c.id)" not in src)
    # One header, one search. The panel heading already names the studio, and
    # a second copy of the name plus a sentence above the level card was noise.
    check("no repeated studio header", "Pronunciation · General American" not in src)
    check("sounds search is the header toggle", "Panels.addSearch('phpanel'" in src)
    check("listen search is the header toggle", "Panels.addSearch('lpanel'" in src)
    check("say search is attached", "PanelSearch.attach('fpanel', '.jn-entry'" in src)
    # The Book paginator turns #phstage into its host, so the stage must be the
    # same column every other book section is. As a row it let the page grow to
    # its content inside a shorter stage and the panel clipped it: the course
    # looked stuck and would not scroll on a phone.
    stage_css = src.split('#phpanel #phstage {', 1)[1].split('}', 1)[0]
    check("sounds stage is the book shell's column",
          'display: flex' in stage_css and 'flex-direction: column' in stage_css
          and 'overflow: hidden' in stage_css,
          "a row stage clips the course instead of scrolling it")
    course_css = src.split('.pn {', 1)[1].split('}', 1)[0]
    check("the course body carries no second scrollbar",
          'overflow-y: auto' not in course_css and 'height: 100%' not in course_css,
          "the page inside the stage is the only scroller")

    # ---- offline bundle ----------------------------------------------
    builder = read(BUILDER)
    check("bundle carries data", '"pronunciation.json"' in builder)
    check("bundle has no stale rewrite", "sections = phoneticSections;" not in builder)
    if BUILT.exists():
        built = read(BUILT)
        check("built page has module", "const Pronunciation = (() => {" in built)
        check("built page loads the course", "loadJSONOnce('pronunciation')" in built)
        check("built page has stage", 'id="phstage"' in built)
        check("apk data copied", APK_DATA.exists(), str(APK_DATA))

    if FAILURES:
        for f in FAILURES:
            print(f"  FAIL  {f}")
        print(f"FAIL {len(FAILURES)} problem(s) in the pronunciation studio")
        return 1
    print(f"PASS {CHECKS}/{CHECKS} checks in the pronunciation studio")
    return 0


if __name__ == "__main__":
    sys.exit(main())
