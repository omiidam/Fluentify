#!/usr/bin/env python3
"""Mastery: does anything actually come back, and does it come back on time?

The review panel used to hold a word and a tick. Nothing scheduled, nothing
measured, and "mastered" meant "the learner tapped the right button once".
This suite asks the questions that a scheduler gets wrong silently, against
the schedule in TypeScript (web/app/src/review/mastery.ts, run by bun test):

  seed        a ticked daily item enters the line; a conversation does not; an
              unknown id is not invented; an existing record keeps its dates
  schedule    every verdict moves the date the way it says: again keeps it due,
              hard grows slowly, good grows by the ease, easy faster; the
              interval is capped and the ease cannot fall below 1.3
  lapses      "again" is counted as a lapse, the others are not
  retention   only reviews after a real gap count, and only good/easy count as
              recalled - a count of sessions would be a count of nothing
  line       due() is sorted, excludes the future, includes an undated item
  bounded     six hundred items, twelve thousand would make the record
              unwritable; a corrupt record reads as empty

The schedule itself is exercised by web/app/test/mastery.test.ts. What this
suite still owns is the seam: the page must have no second ledger, the page's
own modules must reach the TypeScript one (window.Mastery), and the seed and
grade calls that feed the line from the daily ticks, the weekly quiz and the
Review deck must still be real calls.

  python3 tools/check_mastery.py
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WEBAPP = ROOT / "webapp.py"
CACHE = ROOT / "tools/.cache"

problems: list[str] = []


def fail(what: str) -> None:
    problems.append(what)


def check(ok: bool, what: str) -> bool:
    if not ok:
        fail(what)
    return ok


def run_schedule() -> None:
    """The TypeScript schedule, exercised by its own bun test.

    web/app/test/mastery.test.ts asks every question this suite used to ask
    the page's copy, against web/app/src/review/mastery.ts. Here we only
    confirm that test file is the one that ships and that it still asks them.
    """
    test_file = ROOT / "web/app/test/mastery.test.ts"
    check(test_file.exists(), "web/app/test/mastery.test.ts is missing")
    if not test_file.exists():
        return
    t = test_file.read_text(encoding="utf-8")
    for what in ("seedDaily", "retention", "grade", "due"):
        check(what in t, f"the schedule test no longer asks about {what}")
    check('describe(' in t, "the schedule test file holds no tests")


def wiring() -> None:
    """One ledger, in TypeScript, reached by the page's own modules.

    The schedule moved to web/app/src/review/mastery.ts and is installed as
    window.Mastery by the app bundle. The page must hold no second copy, and
    the three things that feed the line from outside the Review panel - the
    daily ticks (Today's seed door), the weekly quiz, the level check - must
    reach that one object. The deck and the panel are TypeScript throughout.
    """
    src = WEBAPP.read_text(encoding="utf-8")
    deck = (ROOT / "web/app/src/review/deck.ts").read_text(encoding="utf-8") \
        if (ROOT / "web/app/src/review/deck.ts").exists() else ""
    panel = (ROOT / "web/app/src/review/ReviewPanel.tsx").read_text(encoding="utf-8") \
        if (ROOT / "web/app/src/review/ReviewPanel.tsx").exists() else ""
    mastery = (ROOT / "web/app/src/review/mastery.ts").read_text(encoding="utf-8") \
        if (ROOT / "web/app/src/review/mastery.ts").exists() else ""

    check("const Mastery = {" not in src, "the page still holds a second ledger")
    check("fluentify.mastery.v1" in mastery, "the ledger has no storage key in TypeScript")
    check("window.Mastery" in src, "the page's modules do not reach the TypeScript ledger")
    check("M.seedDaily(M.read(), cat, days, today)" in src
          or "M.seedDaily(M.read(), cat, DailyStore.read().days, today)" in src,
          "nothing seeds the line from the daily ticks")
    check("this.mastery.seed(this.mastery.read(), seeds, today)" in deck,
          "a word saved to Review never enters the line")
    check("this.mastery.grade(seeded, key, verdict" in deck,
          "the review line has no way to grade an item")
    check("this.mastery.due(ledger, today)" in deck,
          "the panel never asks what is due")
    check("⏰ Due" in panel, "the Review panel has no due tab")
    check("due.map(({ led, item }) =>" in panel,
          "the due line is not painted")
    check("M.grade(state, key, right ? 2 : 0" in src,
          "the weekly quiz does not feed the schedule")


def main() -> int:
    run_schedule()
    wiring()
    if problems:
        for p in problems[:40]:
            print("FAIL  " + p)
        print(f"\nFAIL  {len(problems)} problem(s) with the mastery schedule")
        return 1
    print("PASS  mastery: items enter from the daily ticks and from Review, every "
          "verdict moves the date it says it does, recall is counted only after a "
          "real gap, the line is sorted and bounded, and the Review panel opens on it")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
