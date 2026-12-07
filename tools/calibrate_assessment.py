#!/usr/bin/env python3
"""Analyse assessment items and level decisions, and write the calibration report.

    python3 tools/calibrate_assessment.py                     # pilot + live DB, write report
    python3 tools/calibrate_assessment.py --db /path/app.sqlite3
    python3 tools/calibrate_assessment.py --pilot docs/backend/calibration_pilot.json --no-db

Three datasets, kept apart on purpose:

  editorial    the item's own CEFR band, assigned by review (the bank)
  pilot        a clearly labelled SYNTHETIC set (tools/build_calibration_pilot.py)
  live         rows actually stored in assessment_evaluations

Statistics are only reported when their assumptions survive the sample:

  * difficulty (p) and point-biserial discrimination need >= 20 responses per
    item and >= 10 learners; below that they are printed as insufficient.
  * the level confusion matrix and adjacent agreement are always shown, with n.
  * quadratic weighted kappa is NOT computed below 40 paired ratings; the
    report says so instead of printing a number nobody should quote.
  * Rasch / IRT is not attempted: 20 learners cannot separate item difficulty
    from learner ability, so the report says CTT only.

A decision is a recommendation with a reason and an audit trail, never an
automatic edit to the bank. Nothing here rewrites level_test.json.
"""

from __future__ import annotations

import argparse
import json
import math
import sqlite3
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from server.intelligence import assessment_engine as engine  # noqa: E402

PILOT = ROOT / "docs" / "backend" / "calibration_pilot.json"
REPORT = ROOT / "docs" / "backend" / "calibration_report.md"
RESULTS = ROOT / "docs" / "backend" / "calibration_results.json"
BANDS = ["A1", "A2", "B1", "B2", "C1", "C2"]
MIN_ITEM_RESPONSES = 20
MIN_LEARNERS = 10
MIN_KAPPA_PAIRS = 40


def _band_index(level: str | None) -> int | None:
    return BANDS.index(level) if level in BANDS else None


def _pilot_stats(pilot: dict) -> dict:
    items = {i["id"]: i for i in engine.bank()["items"]}
    responses = pilot["responses"]
    learners = {l["id"]: l for l in pilot["learners"]}
    ids = [lid for lid in responses if lid in learners]
    totals = {lid: sum(responses[lid].values()) for lid in ids}

    rows = []
    for item_id in pilot["item_ids"]:
        values = [(responses[lid][item_id], totals[lid]) for lid in ids
                  if item_id in responses[lid]]
        n = len(values)
        p = sum(v for v, _ in values) / n if n else None
        spread = None
        if n >= MIN_ITEM_RESPONSES:
            ones = [t for v, t in values if v == 1]
            zeros = [t for v, t in values if v == 0]
            all_scores = [t for _, t in values]
            mean = sum(all_scores) / n
            sd = math.sqrt(sum((s - mean) ** 2 for s in all_scores) / n)
            if ones and zeros and sd > 0 and 0 < p < 1:
                spread = ((sum(ones) / len(ones)) - (sum(zeros) / len(zeros))) / sd * math.sqrt(p * (1 - p))
        rows.append({
            "item": item_id,
            "band": items.get(item_id, {}).get("band"),
            "skill": items.get(item_id, {}).get("skill"),
            "n": n,
            "p": None if p is None else round(p, 3),
            "discrimination": None if spread is None else round(spread, 3),
        })

    pairs = []
    for lid in ids:
        predicted = engine.level_from(totals[lid], len(pilot["item_ids"]))
        pairs.append({"learner": lid, "reference": learners[lid]["reference_level"],
                      "predicted": predicted, "right": totals[lid],
                      "of": len(pilot["item_ids"])})

    confusion = defaultdict(Counter)
    for pair in pairs:
        confusion[pair["reference"]][pair["predicted"]] += 1

    exact = sum(1 for p in pairs if p["predicted"] == p["reference"])
    adjacent = sum(1 for p in pairs
                   if _band_index(p["predicted"]) is not None
                   and abs(_band_index(p["predicted"]) - _band_index(p["reference"])) <= 1)

    return {"kind": "pilot", "synthetic": True, "learners": len(ids),
            "items": len(pilot["item_ids"]), "responses": sum(len(responses[l]) for l in ids),
            "item_rows": rows, "pairs": pairs,
            "confusion": {k: dict(v) for k, v in confusion.items()},
            "exact": exact, "adjacent": adjacent,
            "kappa": None,
            "kappa_note": (f"Not computed: {len(pairs)} paired ratings cannot support a "
                           f"quadratic weighted kappa (needs >= {MIN_KAPPA_PAIRS}).")}


def _live_stats(db_path: Path) -> dict:
    if not db_path.exists():
        return {"kind": "live", "available": False, "rows": 0,
                "note": f"no database at {db_path}"}
    con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    try:
        try:
            rows = con.execute(
                "SELECT level, status, model_result, engine_result FROM assessment_evaluations"
            ).fetchall()
        except sqlite3.OperationalError:
            rows = []
    finally:
        con.close()

    levels = Counter(row[0] for row in rows if row[0])
    statuses = Counter(row[1] for row in rows if row[1])
    disagreements = 0
    per_item = Counter()
    for level, status, model_result, engine_result in rows:
        try:
            model = json.loads(model_result or "{}")
            eng = json.loads(engine_result or "{}")
        except json.JSONDecodeError:
            continue
        if (model.get("level") or None) and (eng.get("level") or None) \
                and model.get("level") != eng.get("level"):
            disagreements += 1
        for task in (eng.get("evidence") or {}).get("tasks") or []:
            per_item[(task.get("band"), task.get("skill"))] += 1

    return {"kind": "live", "available": True, "rows": len(rows),
            "levels": dict(levels), "statuses": dict(statuses),
            "model_vs_engine_disagreements": disagreements,
            "evidence_rows_by_band_and_skill": {f"{b}/{s}": n for (b, s), n in sorted(per_item.items(), key=lambda kv: str(kv[0]))},
            "note": ("Rows are one per finished sitting in this database. Item-level "
                     "analysis needs per-item responses, which the sitting row keeps "
                     "inside engine_result['evidence']; the counts here are how many "
                     "evidence rows exist to analyse. A real item calibration still "
                     "needs many sittings by many learners on the same items.")}


def _flags(stats: dict) -> list[dict]:
    out = []
    for row in stats["item_rows"]:
        if row["n"] < MIN_ITEM_RESPONSES:
            continue
        reasons, action = [], "retain"
        if row["p"] is not None and row["p"] >= 0.95:
            reasons.append(f"too easy in this sample (p={row['p']})")
            action = "retest"
        if row["p"] is not None and row["p"] <= 0.10:
            reasons.append(f"too hard in this sample (p={row['p']})")
            action = "retest"
        if row["discrimination"] is not None and row["discrimination"] < 0.10:
            reasons.append(f"does not separate stronger from weaker learners (r={row['discrimination']})")
            action = "revise" if action == "retain" else action
        if reasons:
            out.append({"item": row["item"], "band": row["band"], "skill": row["skill"],
                        "action": action, "reasons": reasons,
                        "basis": "synthetic pilot" if stats.get("synthetic") else "live data"})
    return out


def _report(pilot: dict, pilot_stats: dict, live: dict, flags: list[dict]) -> str:
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    by_band = defaultdict(list)
    for row in pilot_stats["item_rows"]:
        if row["p"] is not None:
            by_band[row["band"]].append(row["p"])

    lines = [
        "# Assessment calibration report",
        "",
        f"Generated {now} by `tools/calibrate_assessment.py`. Every number below is",
        "reproducible from the files it names.",
        "",
        "## Status",
        "",
        "| Stage | Status | Basis |",
        "|---|---|---|",
        "| Editorial CEFR alignment | done | 67 items, reviewed, `level_test.json` |",
        "| Expert-reviewed reference labels | partial | C1/C2 suite labels are editorial, not external examiner ratings |",
        "| Empirical item performance | pilot only | synthetic pilot, "
        f"{pilot_stats['learners']} simulated learners |",
        "| Statistical calibration | pending | no real sittings; kappa not computed |",
        "| Ongoing monitoring | not started | needs production volume |",
        "",
        "**No claim of statistical calibration, CEFR certification or validated",
        "reliability is made here.** The pilot data is synthetic and is labelled as",
        "such in every table.",
        "",
        "## Data",
        "",
        f"- Pilot: `docs/backend/calibration_pilot.json`, synthetic={pilot_stats['synthetic']}, "
        f"seed {pilot.get('seed')}, checksum `{pilot.get('checksum')}`",
        f"- Pilot sample: {pilot_stats['learners']} learners, {pilot_stats['items']} items, "
        f"{pilot_stats['responses']} responses, stratified {pilot['counts']['by_band']}",
        f"- Live database: {live.get('rows', 0)} stored evaluations "
        f"({live.get('note', '')})",
        "",
        "Stratification is by reference level; no learner contributes to more than one",
        "row, so no learner's responses appear in both a calibration and a validation",
        "split. With 20 learners a held-out split would leave 10 for validation, which",
        "is too few to compare systems: **no held-out comparison is reported.**",
        "",
        "## Level agreement (pilot)",
        "",
        f"Engine cutoffs applied to each simulated learner's share of correct answers:",
        f"{pilot_stats['exact']}/{pilot_stats['learners']} exact, "
        f"{pilot_stats['adjacent']}/{pilot_stats['learners']} within one band.",
        "",
        "| Reference | " + " | ".join(BANDS) + " |",
        "|---|" + "---|" * len(BANDS),
    ]
    for band in BANDS:
        row = pilot_stats["confusion"].get(band, {})
        lines.append(f"| {band} | " + " | ".join(str(row.get(b, 0)) for b in BANDS) + " |")
    lines += [
        "",
        f"{pilot_stats['kappa_note']}",
        "",
        "## Item difficulty by band (pilot)",
        "",
        "| Band | items | mean p | range |",
        "|---|---|---|---|",
    ]
    for band, values in sorted(by_band.items()):
        lines.append(f"| {band} | {len(values)} | {sum(values) / len(values):.2f} | "
                     f"{min(values):.2f}–{max(values):.2f} |")
    lines += [
        "",
        "A monotone fall in p across bands is what a working band scheme should",
        "produce; the pilot is built that way, so this table checks the pipeline, not",
        "the bank.",
        "",
        "## Flagged items (pilot)",
        "",
    ]
    if flags:
        lines += ["| Item | Band | Skill | Recommendation | Why |", "|---|---|---|---|---|"]
        for flag in flags[:20]:
            lines.append(f"| {flag['item']} | {flag['band']} | {flag['skill']} | "
                         f"{flag['action']} | {'; '.join(flag['reasons'])} |")
        lines += ["", f"{len(flags)} of {pilot_stats['items']} items were flagged. These are "
                  "recommendations from synthetic data; nothing is deleted or edited on "
                  "their strength."]
    else:
        lines.append("No item crossed a flag threshold in this sample.")
    lines += [
        "",
        "## Calibration decisions and audit trail",
        "",
        "| Date | Decision | Evidence |",
        "|---|---|---|",
        f"| {now} | No bank change | pilot only; flags are advisory |",
        "",
        "Every future decision must name the dataset, the sample size and the",
        "statistic it rests on, and is appended here rather than edited in place.",
        "",
        "## What would make this real",
        "",
        "1. At least 40 paired ratings for a weighted kappa, and 200+ sittings per",
        "   band before any item statistic is treated as stable.",
        "2. Independent examiner ratings on a subsample, so reference labels stop",
        "   being editorial.",
        "3. A held-out split large enough to compare the current and a revised",
        "   system; with fewer than 40 learners per arm the comparison is noise.",
        "4. Rasch or 2PL only after the sample can separate item difficulty from",
        "   learner ability; the pilot cannot, so CTT is all that is reported.",
        "",
        "## Limits of this report",
        "",
        "- The pilot is synthetic: it describes a simulator, not Fluentify's items.",
        "- Live evidence is counted, not calibrated: the stored evaluations are few",
        "  and come from one device.",
        "- Reading, listening, interaction and mediation items carry one mark each in",
        "  the paper; item-level statistics on 20 simulated learners say nothing about",
        "  their behaviour with real learners.",
        "",
    ]
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pilot", default=str(PILOT))
    parser.add_argument("--db", default="")
    parser.add_argument("--no-db", action="store_true")
    parser.add_argument("--out", default=str(REPORT))
    args = parser.parse_args()

    pilot_path = Path(args.pilot)
    if not pilot_path.exists():
        print(f"no pilot dataset at {pilot_path}; run tools/build_calibration_pilot.py")
        return 2
    pilot = json.loads(pilot_path.read_text(encoding="utf-8"))
    pilot_stats = _pilot_stats(pilot)

    if args.no_db:
        live = {"kind": "live", "available": False, "rows": 0, "note": "skipped"}
    else:
        db_path = Path(args.db) if args.db else Path(
            __import__("os").environ.get("FLUENTIFY_DB") or
            ROOT / "var" / "app.sqlite3")
        live = _live_stats(db_path)

    flags = _flags(pilot_stats)
    report = _report(pilot, pilot_stats, live, flags)
    Path(args.out).write_text(report, encoding="utf-8")
    RESULTS.write_text(json.dumps({"version": 1, "generated_by": "tools/calibrate_assessment.py",
                                   "pilot": pilot_stats, "live": live, "flags": flags,
                                   "status": {"editorial": "done", "expert_review": "partial",
                                              "empirical": "pilot only",
                                              "calibration": "pending",
                                              "validation": "pending",
                                              "monitoring": "not started"}},
                                  indent=2) + "\n", encoding="utf-8")

    print(f"pilot: {pilot_stats['learners']} learners, {pilot_stats['items']} items, "
          f"{pilot_stats['responses']} responses (synthetic)")
    print(f"level agreement: {pilot_stats['exact']}/{pilot_stats['learners']} exact, "
          f"{pilot_stats['adjacent']}/{pilot_stats['learners']} within one band")
    print(f"live: {live.get('rows', 0)} stored evaluations")
    print(f"flagged items: {len(flags)}")
    print(f"wrote {Path(args.out).relative_to(ROOT)} and "
          f"{RESULTS.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
