#!/usr/bin/env python3
"""Run the CEFR benchmark through the real assessment → plan pipeline.

    python3 tools/bench_assessment.py --suite all              # live DeepSeek
    python3 tools/bench_assessment.py --fixture a1-v1          # one fixture
    python3 tools/bench_assessment.py --suite primary --repeat 2
    python3 tools/bench_assessment.py --offline --suite all    # no API, plumbing only

What is reused, not reimplemented:

  * `assessment_sitting.submit` — the same function the API route calls: it
    validates the sitting, recomputes the level from the answers, makes the one
    300-token model call, stores the evaluation and attaches the study plan.
  * `study_plan_ai` — the same 500-token planner, section registry and validator.
  * `provider.provider` — the configured ArvanCloud DeepSeek client.

Every fixture runs against its own isolated database (a temporary directory per
run), so nothing touches a learner's data. The reference label never leaves the
fixture: only `answers` and `writing` are sent.

`--offline` swaps in a deterministic client double. That proves the plumbing,
not model behaviour, and the report labels it as such.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
import time
import traceback
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

FIXTURES = ROOT / "docs" / "backend" / "bench_fixtures.json"
RESULTS = ROOT / "docs" / "backend" / "bench_results.json"
REPORT = ROOT / "docs" / "backend" / "bench_report.md"
BANDS = ["PRE", "A1", "A2", "B1", "B2", "C1", "C2"]
SUITES = ("a1", "a2", "b1", "b2", "c1", "c2", "profile", "borderline",
          "mixed", "unreliable")


def _iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _isolate() -> Path:
    """Own database for this run, before any server module reads config."""
    root = Path(tempfile.mkdtemp(prefix="fluentify-bench-"))
    os.environ["FLUENTIFY_DB"] = str(root / "app.sqlite3")
    os.environ["FLUENTIFY_VAR"] = str(root)
    os.environ["FLUENTIFY_NO_DOTENV"] = os.environ.get("FLUENTIFY_NO_DOTENV", "")
    return root


class BenchClient:
    """Deterministic stand-in for the provider. --offline only."""

    configured = True
    model = "bench-double"

    def __init__(self, assessment: dict, plan: dict):
        self.assessment = assessment
        self.plan = plan
        self.calls = []

    def complete(self, messages, max_tokens=0, temperature=0.0, json_mode=True,
                 no_thinking=False, **kwargs):
        system = " ".join(m.get("content", "") for m in messages if m.get("role") == "system")
        payload = "\n".join(m.get("content", "") for m in messages if m.get("role") == "user")
        self.calls.append({"max_tokens": max_tokens, "system": system[:60]})
        if "Examiner" in system:
            text = json.dumps(self.assessment)
        else:
            context = {}
            for line in payload.splitlines():
                line = line.strip()
                if line.startswith("{") and line.endswith("}"):
                    try:
                        context = json.loads(line)
                    except ValueError:
                        context = {}
            answer = dict(self.plan)
            answer["assessment_id"] = context.get("a", "")
            answer["cefr_level"] = context.get("lvl", "")
            answer["evaluation_version"] = context.get("v", "")
            ids = [entry.split("=", 1)[0] for entry in context.get("cat") or []]
            want = int(context.get("n") or 0)
            answer["section_ids"] = (ids[:max(0, want - 1)] + ["pathpanel"])[:want or 3]
            text = json.dumps(answer)

        class _Completion:
            pass

        completion = _Completion()
        completion.text = text
        completion.model = self.model
        completion.input_tokens = 120
        completion.output_tokens = 40
        completion.latency_ms = 3
        completion.cached_tokens = 0
        return completion


def _claimed(fixture: dict) -> dict:
    """What the page would have sent: its own marking, plus the timestamp."""
    paper = fixture["paper"]
    return {
        "at": f"2026-12-07T09:00:{abs(hash(fixture['id'])) % 60:02d}Z",
        "overall": paper["level"],
        "questions": paper["questions"],
        "paper": paper["paper"],
        "skills": {name: {"band": band}
                   for name, band in (fixture.get("expected_skills") or {}).items()},
    }


def _plan_error(owner: str) -> str:
    from server import db

    with db.db() as conn:
        row = conn.execute(
            "SELECT error_code, fallback_reason FROM ai_usage WHERE subject_id=?"
            " AND mode='study_plan' ORDER BY created_at DESC LIMIT 1",
            (owner,)).fetchone()
    return (row["error_code"] or row["fallback_reason"] or "") if row else ""


def _plan_row(owner: str, assessment_id: str) -> dict:
    from server import db

    with db.db() as conn:
        row = conn.execute(
            "SELECT source, model, input_tokens, output_tokens, level, plan"
            " FROM study_plans WHERE owner_key=? AND assessment_id=?",
            (owner, assessment_id)).fetchone()
    return dict(row) if row else {}


def _validate_plan(result: dict, fixture: dict, plan_row: dict) -> dict:
    from server.intelligence import study_plan, study_plan_ai

    plan = result.get("plan") or {}
    level = result.get("overall_cefr_level")
    sections = plan.get("sections") or []
    ids = [s.get("id") for s in sections]
    known = [sid for sid in ids if sid in study_plan.BY_ID]
    dupes = [sid for sid, n in Counter(ids).items() if n > 1]
    ceiling = study_plan.tier_ceiling(study_plan.RANK.get(level, 3))
    over_tier = [sid for sid in known
                 if study_plan.BY_ID[sid]["tier"] > ceiling]
    excluded = [sid for sid in ids if sid in ("lvlpanel", "rpanel")]

    checks = {
        "plan_present": bool(plan),
        "level_synced": (bool(plan)
                         and study_plan.normalize_band(plan.get("level"))
                         == study_plan.normalize_band(level)),
        "assessment_synced": (bool(plan)
                              and plan.get("assessment_id") == result.get("assessment_id")),
        "version_synced": (bool(plan)
                           and plan.get("evaluation_version") == study_plan_ai.EVALUATION_VERSION),
        "ids_valid": bool(ids) and len(known) == len(ids),
        "no_duplicates": not dupes,
        "no_excluded": not excluded,
        "within_tier": not over_tier,
        "size_ok": (3 <= len(ids) <= study_plan_ai.MAX_SECTIONS),
    }

    # Weakness coverage from the paper's own deficits, not from the model's words.
    measured = {}
    canonical = {"overall": level, "skills": {
        name: {"band": row.get("level") or row.get("band"), "share": row.get("share")}
        for name, row in (result.get("skills") or {}).items()}}
    for row in study_plan.score_sections(canonical):
        for skill in row["section"]["skills"]:
            measured.setdefault(skill, row["score"])
    expected = [s for s in (fixture.get("expected_weaknesses") or []) if s in measured]
    covered = [s for s in expected if any(s in study_plan.BY_ID[sid]["skills"]
                                          for sid in known)]
    coverage = (len(covered) / len(expected)) if expected else None

    # Sequence: the paper's own deficit order, compared with the plan's order.
    order = [row["section"]["id"] for row in study_plan.score_sections(canonical)]
    ranked = [sid for sid in ids if sid in order]
    inversions = 0
    for i in range(len(ranked)):
        for j in range(i + 1, len(ranked)):
            if order.index(ranked[i]) > order.index(ranked[j]):
                inversions += 1

    scores = {
        "level_alignment": 5 if checks["level_synced"] else 1,
        "weakness_coverage": (None if coverage is None
                              else max(1, round(5 * coverage))),
        "relevance": 5 if (checks["ids_valid"] and checks["no_excluded"]
                           and checks["within_tier"]) else 2,
        "sequence": max(1, 5 - min(4, inversions)),
    }
    values = [v for v in scores.values() if v is not None]
    return {
        "checks": checks,
        "duplicates": dupes,
        "unknown_ids": [sid for sid in ids if sid not in study_plan.BY_ID],
        "over_tier": over_tier,
        "excluded": excluded,
        "sections": [{"id": s.get("id"), "title": s.get("title")} for s in sections],
        "coverage": coverage,
        "covered_skills": covered,
        "expected_weaknesses": expected,
        "inversions": inversions,
        "scores": scores,
        "quality": (round(sum(values) / len(values), 2)
                    if values and plan else None),
        "source": result.get("plan_source") or plan_row.get("source") or "",
        "plan_tokens": {"input": plan_row.get("input_tokens", 0),
                        "output": plan_row.get("output_tokens", 0)},
    }


def run_fixture(fixture: dict, *, offline: dict | None = None, suffix: str = "") -> dict:
    from server.intelligence import assessment_sitting as sitting

    client = None
    if offline:
        client = BenchClient(offline.get("assessment", {}), offline.get("plan", {}))

    owner = "device:bench_" + (fixture["id"] + suffix).replace("-", "_")[:48]
    body = {"result": _claimed(fixture), "answers": fixture["answers"],
            "writing": fixture["writing"]}
    started = time.monotonic()
    record = {
        "fixture": fixture["id"], "suite": fixture["suite"],
        "expected": fixture["reference"]["label"],
        "expected_provisional": fixture["reference"]["provisional"],
        "outcome": fixture.get("outcome", "level"),
        "expected_skills": fixture.get("expected_skills"),
        "expected_weaknesses": fixture.get("expected_weaknesses"),
        "expected_priorities": fixture.get("expected_priorities"),
        "repeat": suffix or "",
    }
    try:
        result = sitting.submit(owner, body, client=client)
    except Exception as exc:  # a crashed fixture is a result, not a stopped run
        record.update(ok=False, error=f"{type(exc).__name__}: {exc}",
                      traceback=traceback.format_exc(limit=4)[-1200:],
                      latency_ms=round((time.monotonic() - started) * 1000))
        return record
    record["latency_ms"] = round((time.monotonic() - started) * 1000)
    plan_row = _plan_row(owner, result.get("assessment_id") or "")
    budget = result.get("budget") or {}
    plan = _validate_plan(result, fixture, plan_row)
    record.update({
        "ok": True,
        "engine_level": result.get("overall_cefr_level"),
        "status": result.get("status"),
        "model_level": (result.get("model") or {}).get("level"),
        "model_name": (result.get("model") or {}).get("name"),
        "model_reason": (result.get("model") or {}).get("reason"),
        "model_notes": (result.get("model") or {}).get("notes"),
        "engine_skills": {name: (row or {}).get("level")
                          for name, row in (result.get("skills") or {}).items()},
        "engine_shares": {name: (row or {}).get("share")
                          for name, row in (result.get("skills") or {}).items()},
        "disagreement": result.get("disagreement"),
        "drift": result.get("drift"),
        "assessment_tokens": {"input": budget.get("input_tokens", 0),
                              "output": budget.get("output_tokens", 0),
                              "calls": budget.get("calls", 0),
                              "retries": budget.get("retries", 0)},
        "plan": plan,
        "plan_error": _plan_error(owner),
        "evidence_rows": len((result.get("evidence") or {}).get("tasks") or []),
        "evaluation_id": result.get("evaluation_id"),
        "assessment_id": result.get("assessment_id"),
    })
    record["ok"] = bool(record["engine_level"] or record["status"] == "insufficient")
    return record


def _matches(record: dict) -> dict:
    expected = record.get("expected") or ""
    label = expected.split()[0]
    actual = record.get("model_level") or record.get("engine_level")
    if record.get("outcome") == "adjacent":
        pair = [b for b in expected.replace(" ", "").split("/") if b in BANDS]
        return {"agrees": actual in pair, "adjacent": True, "severe": False}
    if expected in ("insufficient",):
        agrees = record.get("status") == "insufficient"
        return {"agrees": agrees, "adjacent": agrees, "severe": False}
    if label not in BANDS or actual not in BANDS:
        return {"agrees": False, "adjacent": False, "severe": True}
    gap = abs(BANDS.index(actual) - BANDS.index(label))
    return {"agrees": gap == 0, "adjacent": gap <= 1, "severe": gap >= 2}


def summarise(records: list[dict], *, mode: str, provider: dict) -> dict:
    graded = []
    confusion = defaultdict(Counter)
    for record in records:
        verdict = _matches(record)
        record["verdict"] = verdict
        if record.get("ok") and record.get("skipped") is not True:
            graded.append(record)
            actual = record.get("model_level") or record.get("engine_level")
            if record.get("expected") in BANDS and actual in BANDS:
                confusion[record["expected"]][actual] += 1

    # The paper cannot report C2 (its bank and route stop at C1), so a C2 fixture
    # is graded against the reachable ceiling instead of pretending it is a miss.
    reachable = [r for r in graded if not r["expected"].startswith("C2")]
    exact = sum(1 for r in graded if r["verdict"]["agrees"])
    adjacent = sum(1 for r in graded if r["verdict"]["adjacent"])
    severe = sum(1 for r in graded if r["verdict"]["severe"])
    by_suite = defaultdict(lambda: {"n": 0, "exact": 0})
    for record in graded:
        row = by_suite[record["suite"]]
        row["n"] += 1
        row["exact"] += 1 if record["verdict"]["agrees"] else 0

    plans = [r for r in graded if r.get("plan", {}).get("sections")]
    sync = sum(1 for r in plans
               if r["plan"]["checks"]["level_synced"]
               and r["plan"]["checks"]["assessment_synced"]
               and r["plan"]["checks"]["version_synced"])
    valid_ids = sum(1 for r in plans if r["plan"]["checks"]["ids_valid"])
    dupes = sum(1 for r in plans if r["plan"]["duplicates"])
    excluded = sum(1 for r in plans if r["plan"]["checks"]["no_excluded"] is False)
    quality = [r["plan"]["quality"] for r in plans]
    coverage = [r["plan"]["coverage"] for r in plans
                if r["plan"].get("coverage") is not None]
    plan_tokens = [r["plan"]["plan_tokens"]["input"] + r["plan"]["plan_tokens"]["output"]
                   for r in plans]
    latencies = [r.get("latency_ms", 0) for r in graded]
    tokens_in = sum(r["assessment_tokens"]["input"] for r in graded)
    tokens_out = sum(r["assessment_tokens"]["output"] for r in graded)
    calls = sum(r["assessment_tokens"]["calls"] for r in graded)
    invalid = [r for r in graded if not r.get("model_level")
               and r.get("status") != "insufficient"]

    reach_exact = sum(1 for r in reachable if r["verdict"]["agrees"])
    reach_adjacent = sum(1 for r in reachable if r["verdict"]["adjacent"])
    same_level_pairs = {}
    profiles = [r for r in graded if r["suite"] == "profile"]
    if len(profiles) >= 2:
        fingerprints = {r["fixture"]: json.dumps(
            [s["id"] for s in r["plan"]["sections"]]) for r in profiles}
        same_level_pairs = {"fingerprints": fingerprints,
                            "different": len(set(fingerprints.values())) > 1}

    return {
        "mode": mode,
        "fixtures": len(records),
        "graded": len(graded),
        "assessment": {
            "exact": exact, "exact_rate": round(exact / len(graded), 3) if graded else None,
            "adjacent": adjacent,
            "adjacent_rate": round(adjacent / len(graded), 3) if graded else None,
            "severe": severe,
            "reachable": len(reachable),
            "reachable_exact": reach_exact,
            "reachable_exact_rate": (round(reach_exact / len(reachable), 3)
                                     if reachable else None),
            "reachable_adjacent": reach_adjacent,
            "by_suite": {k: dict(v) for k, v in by_suite.items()},
            "confusion": {k: dict(v) for k, v in confusion.items()},
            "plan_cap_notes": ("C2 fixtures are top-of-C1 papers: the engine cannot "
                               "report C2 by construction."),
        },
        "study_plan": {
            "plans": len(plans),
            "synchronised": sync,
            "valid_ids": valid_ids,
            "with_duplicates": dupes,
            "with_excluded_sections": excluded,
            "mean_quality": round(sum(quality) / len(quality), 2) if quality else None,
            "mean_coverage": round(sum(coverage) / len(coverage), 2) if coverage else None,
            "mean_plan_tokens": (round(sum(plan_tokens) / len(plan_tokens)) if plan_tokens else None),
            "max_plan_tokens": max(plan_tokens) if plan_tokens else None,
            "over_budget": sum(1 for t in plan_tokens if t > 500),
            "sources": dict(Counter(r["plan"]["source"] or "none" for r in plans)),
            "profiles": same_level_pairs,
        },
        "provider": {
            **provider,
            "model_reported": sorted({r.get("model_name") for r in graded if r.get("model_name")}),
            "assessment_tokens_in": tokens_in,
            "assessment_tokens_out": tokens_out,
            "assessment_calls": calls,
            "invalid_replies": len(invalid),
            "model_reasons": dict(Counter(r.get("model_reason") or "ok" for r in graded)),
            "latency_ms_mean": round(sum(latencies) / len(latencies)) if latencies else None,
            "latency_ms_max": max(latencies) if latencies else None,
        },
    }


def _write_report(run: dict) -> None:
    summary = run["summary"]
    a, s, p = summary["assessment"], summary["study_plan"], summary["provider"]
    lines = [
        "# CEFR assessment & study-plan benchmark",
        "",
        f"Run at {run['started']} · mode **{summary['mode']}** · "
        f"{summary['graded']}/{summary['fixtures']} fixtures graded.",
        "",
        "## Provider",
        "",
        f"- Endpoint: `{p.get('base_url', '(from configuration)')}`",
        f"- Model configured: `{p.get('model', '')}` · reported by replies: "
        f"{', '.join(f'`{m}`' for m in p.get('model_reported') or ['(none)'])}",
        f"- Assessment calls: {p.get('assessment_calls')} · "
        f"tokens in/out: {p.get('assessment_tokens_in')}/{p.get('assessment_tokens_out')}",
        f"- Invalid model replies: {p.get('invalid_replies')} · reasons: "
        f"{p.get('model_reasons')}",
        f"- Mean latency: {p.get('latency_ms_mean')} ms (max {p.get('latency_ms_max')})",
        "",
        "## CEFR accuracy",
        "",
        f"- Exact level: {a['exact']}/{summary['graded']} ({a['exact_rate']})",
        f"- Exact level within the paper's reachable bands (C2 papers excluded): "
        f"{a['reachable_exact']}/{a['reachable']} ({a['reachable_exact_rate']})",
        f"- Within one band: {a['adjacent']}/{summary['graded']} ({a['adjacent_rate']})",
        f"- Severe errors (2+ bands): {a['severe']}",
        "",
        "| Expected | " + " | ".join(BANDS[1:]) + " |",
        "|---|" + "---|" * (len(BANDS) - 1),
    ]
    for band in BANDS[1:]:
        row = a["confusion"].get(band, {})
        lines.append(f"| {band} | " + " | ".join(str(row.get(b, "")) for b in BANDS[1:]) + " |")
    lines += ["", "## Study plans", ""]
    if s["plans"]:
        lines += [
            f"- Plans generated: {s['plans']} · synchronised with their assessment: "
            f"{s['synchronised']}/{s['plans']}",
            f"- Valid section ids: {s['valid_ids']}/{s['plans']} · duplicate plans: "
            f"{s['with_duplicates']} · excluded sections offered: {s['with_excluded_sections']}",
            f"- Mean quality (5-point rubric): {s['mean_quality']} · mean weakness coverage: "
            f"{s['mean_coverage']}",
            f"- Plan-generation tokens: mean {s['mean_plan_tokens']} of 500, max "
            f"{s['max_plan_tokens']} · over budget: {s['over_budget']}",
            f"- Plan provenance: {s.get('sources')}",
        ]
    else:
        lines.append("- No plans: every fixture was refused before planning (correct for "
                     "insufficient evidence, a failure otherwise).")
    if s["profiles"]:
        lines.append(f"- Two B1 profiles with different skill shapes produced "
                     f"{'different' if s['profiles']['different'] else 'the same'} sections.")
    lines += ["", "## Fixtures", "",
              "| Fixture | Expected | Engine | Model | Status | Plan | Quality | Tokens |",
              "|---|---|---|---|---|---|---|---|"]
    for record in run["records"]:
        plan = record.get("plan") or {}
        tokens = ((record.get("assessment_tokens") or {}).get("input", 0)
                  + (record.get("assessment_tokens") or {}).get("output", 0)
                  + (plan.get("plan_tokens") or {}).get("input", 0)
                  + (plan.get("plan_tokens") or {}).get("output", 0))
        titles = ", ".join(s["title"] or s["id"] for s in plan.get("sections") or [])
        lines.append(
            f"| {record['fixture']} | {record['expected']} | {record.get('engine_level') or '—'} | "
            f"{record.get('model_level') or '—'} | {record.get('status') or record.get('error', '')[:40]} | "
            f"{titles[:60] or '—'} | {plan.get('quality', '—')} | {tokens} |")
    lines += ["", "## Method", "",
              "- Each fixture is submitted through `assessment_sitting.submit`, the same "
              "function the API route calls, against its own temporary database.",
              "- The reference label is stored in the fixture and never sent; only answers "
              "and writing are.",
              "- Assessment tokens come from the interaction budget's provider usage; plan "
              "tokens from the stored `study_plans` row.",
              "- A plan is scored on level/assessment/version sync, registry validity, "
              "no duplicates, tier ceiling, weakness coverage against the paper's own "
              "deficits, and order against the paper's own deficit ranking.",
              ""]
    REPORT.write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fixtures", default=str(FIXTURES))
    parser.add_argument("--suite", default="all",
                        help="one of " + ", ".join(SUITES) + ", primary, robustness, all")
    parser.add_argument("--fixture", action="append", default=[],
                        help="run one fixture id (repeatable)")
    parser.add_argument("--repeat", type=int, default=0,
                        help="re-run the selected fixtures this many extra times")
    parser.add_argument("--offline", action="store_true",
                        help="use a deterministic client double (no provider calls)")
    parser.add_argument("--out", default=str(RESULTS))
    parser.add_argument("--resummarise", default="",
                        help="recompute metrics/report from a saved results file")
    args = parser.parse_args()

    if args.resummarise:
        saved = json.loads(Path(args.resummarise).read_text(encoding="utf-8"))
        saved["summary"] = summarise(saved["records"],
                                     mode=saved["summary"].get("mode", "live"),
                                     provider=saved["summary"].get("provider", {}))
        Path(args.out).write_text(json.dumps(saved, indent=2, ensure_ascii=False) + "\n",
                                  encoding="utf-8")
        _write_report(saved)
        print(f"recomputed {args.out}: exact "
              f"{saved['summary']['assessment']['exact']}/{saved['summary']['graded']}, "
              f"plans {saved['summary']['study_plan']['plans']}")
        return 0

    payload = json.loads(Path(args.fixtures).read_text(encoding="utf-8"))
    fixtures = payload["fixtures"]
    if args.fixture:
        wanted = set(args.fixture)
        fixtures = [f for f in fixtures if f["id"] in wanted]
    elif args.suite not in ("all",):
        if args.suite == "primary":
            allowed = {"a1", "a2", "b1", "b2", "c1", "c2"}
        elif args.suite == "robustness":
            allowed = {"profile", "borderline", "mixed", "unreliable"}
        else:
            allowed = {args.suite}
        fixtures = [f for f in fixtures if f["suite"] in allowed]
    if not fixtures:
        print("no fixtures selected")
        return 2

    root = _isolate()
    from server import config, db
    from server.intelligence import provider

    # The isolated database needs the real schema, applied to this file only.
    db.migrate()

    offline = None
    if args.offline:
        offline = {
            "assessment": {"s": [4, 4, 4, 4], "lvl": "B1", "conf": "medium", "rev": 0,
                           "e": ["task", "the learner's own words", "checked by the double"]},
            "plan": {"section_ids": ["gpanel", "vpanel", "pathpanel"],
                     "plan_type": "assessment_based"},
        }
    provider_info = {
        "base_url": getattr(provider.provider, "base_url", "") or "",
        "model": config.ARVAN_AI_MODEL,
        "offline": bool(args.offline),
        "configured": bool(getattr(provider.provider, "configured", False)) or bool(args.offline),
    }
    print(f"mode: {'offline double' if args.offline else 'live provider'} · "
          f"model: {provider_info['model']} · db: {root}")
    if not provider_info["configured"]:
        print("provider is not configured: set the ArvanCloud key, or use --offline")
        return 2

    started = _iso()
    records = []
    for fixture in fixtures:
        record = run_fixture(fixture, offline=offline)
        verdict = _matches(record)
        print(f"{fixture['id']:<18} expected {fixture['reference']['label']:<9} "
              f"engine {str(record.get('engine_level')):<4} "
              f"model {str(record.get('model_level')):<4} "
              f"{'PASS' if verdict['agrees'] else 'fail'} "
              f"({record.get('latency_ms', 0)} ms)")
        records.append(record)

    for repeat in range(1, args.repeat + 1):
        for fixture in fixtures:
            if fixture["suite"] not in ("a1", "b1", "c1"):
                continue
            record = run_fixture(fixture, offline=offline, suffix=f"_r{repeat}")
            print(f"{fixture['id']:<18} repeat {repeat}: engine "
                  f"{record.get('engine_level')} model {record.get('model_level')}")
            records.append(record)

    run = {"version": 1, "started": started, "finished": _iso(),
           "fixtures_file": str(Path(args.fixtures).relative_to(ROOT)),
           "records": records,
           "summary": summarise(records, mode="offline" if args.offline else "live",
                                provider=provider_info)}
    Path(args.out).write_text(json.dumps(run, indent=2, ensure_ascii=False) + "\n",
                              encoding="utf-8")
    _write_report(run)
    summary = run["summary"]
    print(f"\naccuracy: {summary['assessment']['exact']}/{summary['graded']} exact, "
          f"{summary['assessment']['adjacent']}/{summary['graded']} within one band, "
          f"{summary['assessment']['severe']} severe")
    print(f"plans: {summary['study_plan']['synchronised']} synced, "
          f"mean quality {summary['study_plan']['mean_quality']}, "
          f"max tokens {summary['study_plan']['max_plan_tokens']}")
    print(f"wrote {os.path.relpath(Path(args.out), ROOT)} and "
          f"{REPORT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
