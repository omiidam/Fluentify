#!/usr/bin/env python3
"""Run the reference-labelled C1/C2 suite through the real writing evaluator.

    python3 tools/c2_reference.py --check          # structure and descriptor coverage
    python3 tools/c2_reference.py --live            # call the provider, write results
    python3 tools/c2_reference.py --results docs/backend/c2_results.json

What this can and cannot establish:

  * It can establish whether the evaluator, given a matched pair of responses
    written for the same C2 task, separates the C1 sample from the C2 sample.
  * It cannot establish C2 proficiency coverage for reading, listening,
    speaking or the live paper, because the active bank stops at C1 (see
    framework BANDS) and the live paper has no C2 items at all.
  * The reference labels are editorial, not independent examiner ratings. A
    pair separation is evidence about the evaluator, not a validation of the
    labels.

--live spends provider credit: one call per response (six calls for this suite).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
SUITE = ROOT / "docs" / "backend" / "c2_suite.json"
RESULTS = ROOT / "docs" / "backend" / "c2_results.json"
LEVELS = ["PRE", "A1", "A2", "B1", "B2", "C1", "C2"]

# The nine abilities the C2 brief asks for, and where this suite touches them.
COVERAGE = {
    "subtle semantic distinctions": ["c2-semantic"],
    "idiomatic precision": ["c2-register"],
    "register adaptation": ["c2-register"],
    "complex inference": ["c2-discourse"],
    "sophisticated discourse": ["c2-discourse"],
    "stylistic flexibility": ["c2-style"],
    "advanced paraphrasing": ["c2-register", "c2-style"],
    "nuanced written communication": ["c2-semantic", "c2-discourse"],
    "complex language comprehension": [],
}


def load(path: Path = SUITE) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def cases(suite: dict) -> list[dict]:
    out = []
    for task in suite["tasks"]:
        for response in task["responses"]:
            out.append({
                "id": response["id"],
                "task_id": task["id"],
                "focus": task["focus"],
                "task": task["prompt"],
                "response": response["text"],
                "human_level": response["reference_label"],
                "reference_notes": response.get("reference_notes", ""),
                "criteria": task.get("criteria", []),
            })
    return out


def check(suite: dict) -> int:
    problems, notes = [], []
    tasks = suite.get("tasks") or []
    if not tasks:
        problems.append("no tasks")
    ids = set()
    for task in tasks:
        for field in ("id", "focus", "prompt", "criteria", "responses"):
            if not task.get(field):
                problems.append(f"{task.get('id', '?')}: missing {field}")
        labels = [r.get("reference_label") for r in task.get("responses") or []]
        if sorted(labels) != ["C1", "C2"]:
            problems.append(f"{task.get('id')}: needs one C1 and one C2 response, got {labels}")
        for response in task.get("responses") or []:
            rid = response.get("id")
            if rid in ids:
                problems.append(f"duplicate response id {rid}")
            ids.add(rid)
            if len(str(response.get("text", "")).split()) < 70:
                problems.append(f"{rid}: shorter than 70 words, thin for a C1/C2 judgement")
            if not (response.get("reference_notes") or "").strip():
                problems.append(f"{rid}: no reference notes, so the label cannot be audited")

    for ability, task_ids in COVERAGE.items():
        known = [t["id"] for t in tasks]
        missing = [t for t in task_ids if t not in known]
        if missing:
            problems.append(f"{ability}: coverage points at unknown task(s) {missing}")
        if not task_ids:
            notes.append(f"{ability}: not covered by this suite")

    print(f"suite: {len(tasks)} tasks, {len(ids)} responses, "
          f"{len({t['focus'] for t in tasks})} distinct focuses")
    for task in tasks:
        sizes = ", ".join(f"{r['reference_label']}={len(r['text'].split())}w"
                          for r in task["responses"])
        print(f"  {task['id']:<14} {task['focus']:<36} {sizes}")
    print("\ndescriptor coverage:")
    for ability, task_ids in COVERAGE.items():
        mark = "covered    " if task_ids else "NOT COVERED"
        print(f"  {mark} {ability}"
              + (f" ({', '.join(task_ids)})" if task_ids else ""))
    for note in notes:
        print(f"  note: {note}")
    for problem in problems:
        print(f"PROBLEM: {problem}")
    print("\nOK" if not problems else f"\n{len(problems)} problem(s)")
    return 0 if not problems else 1


def _json_text(text: str) -> str:
    """The provider sometimes fences its JSON; unwrap before parsing."""
    body = text.strip()
    if body.startswith("```"):
        body = re.sub(r"^```[a-zA-Z]*\s*", "", body)
        body = re.sub(r"```\s*$", "", body)
    return body


def run_live(suite: dict, cap: int = 0, attempts: int = 2) -> dict:
    from server.intelligence import assessment, prompts, provider

    if not provider.provider.configured:
        raise SystemExit("ARVAN_AI_API_KEY is not configured; cannot run --live")

    rows, tokens_in, tokens_out = [], 0, 0
    for case in cases(suite):
        rubric, _ = assessment.rubric_text("C2")
        messages = prompts.assessment_messages(
            case["task"], case["response"], "C2", rubric,
            descriptors=assessment.descriptors("C2"))
        validated, completion, failure = None, None, ""
        # Two attempts: the reply budget is 300 tokens, and a model that starts
        # reasoning in prose runs out before it writes the JSON. A retry is the
        # only lever available without raising the budget.
        for attempt in range(1, attempts + 1):
            completion = provider.provider.complete(
                messages,
                max_tokens=cap or prompts.MAX_OUTPUT["assessment"],
                temperature=0.0, json_mode=True)
            tokens_in += completion.input_tokens
            tokens_out += completion.output_tokens
            try:
                validated = assessment._validate(
                    assessment._extract_json(_json_text(completion.text)),
                    case["response"], "C2")
                break
            except ValueError as exc:
                failure = f"{exc}"
                print(f"{case['id']:<20} attempt {attempt}: unusable reply ({exc}); "
                      f"first 120 chars: {completion.text[:120]!r}")
        if validated is None:
            rows.append({"id": case["id"], "task_id": case["task_id"],
                         "focus": case["focus"], "reference_label": case["human_level"],
                         "predicted_level": None, "mapped_level": None,
                         "weighted_score": None, "scores": {}, "evidence_quotes": 0,
                         "confidence": "none", "validity": "unusable",
                         "needs_human_review": True, "unusable": failure,
                         "input_tokens": 0, "output_tokens": 0})
            continue
        result = assessment.engine_level(validated, "C2")
        rows.append({
            "id": case["id"], "task_id": case["task_id"], "focus": case["focus"],
            "reference_label": case["human_level"],
            "predicted_level": result["final_level"],
            "mapped_level": result["mapped_level"],
            "weighted_score": result["weighted_score"],
            "scores": validated["scores"],
            "evidence_quotes": len(validated.get("evidence") or []),
            "confidence": validated["confidence"],
            "validity": validated["validity"],
            "needs_human_review": validated["needs_human_review"],
            "input_tokens": completion.input_tokens,
            "output_tokens": completion.output_tokens,
            "unusable": "",
        })
        print(f"{case['id']:<20} ref={case['human_level']} "
              f"predicted={result['final_level']} score={result['weighted_score']} "
              f"tokens={completion.input_tokens + completion.output_tokens}")

    payload = {
        "version": 1,
        "generated_by": "tools/c2_reference.py --live",
        "suite": SUITE.name,
        "target_level": "C2",
        "max_tokens": cap or 300,
        "budget_note": ("300 tokens is the app's frozen interaction budget. A larger "
                        "cap is a diagnostic run of the same prompt, not a product "
                        "change, and is labelled as such in the report."),
        "model_rows": rows,
        "tokens": {"input": tokens_in, "output": tokens_out},
        "analysis": analyse(rows),
    }
    target = RESULTS if not cap else RESULTS.with_name(f"c2_results_cap{cap}.json")
    target.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(f"\nwrote {target.relative_to(ROOT)}")
    return payload


def analyse(rows: list[dict]) -> dict:
    """Per-task separation, and how often the pair comes out in order."""
    by_task: dict[str, dict] = {}
    for row in rows:
        by_task.setdefault(row["task_id"], {})[row["reference_label"]] = row

    pairs, correct, tied, inverted = [], 0, 0, 0
    for task_id, pair in sorted(by_task.items()):
        low = pair.get("C1") or {}
        high = pair.get("C2") or {}
        low_level, high_level = low.get("predicted_level"), high.get("predicted_level")
        order = None
        if low_level in LEVELS and high_level in LEVELS:
            gap = LEVELS.index(high_level) - LEVELS.index(low_level)
            order = "separated" if gap > 0 else ("tied" if gap == 0 else "inverted")
        if order == "separated":
            correct += 1
        elif order == "tied":
            tied += 1
        elif order == "inverted":
            inverted += 1
        pairs.append({
            "task_id": task_id,
            "c1_predicted": low_level, "c2_predicted": high_level,
            "c1_score": low.get("weighted_score"), "c2_score": high.get("weighted_score"),
            "order": order,
        })

    exact = sum(1 for row in rows if row["predicted_level"] == row["reference_label"])
    within_one = sum(
        1 for row in rows
        if row["predicted_level"] in LEVELS and row["reference_label"] in LEVELS
        and abs(LEVELS.index(row["predicted_level"]) - LEVELS.index(row["reference_label"])) <= 1)

    return {
        "rows": len(rows),
        "pairs": pairs,
        "pairs_separated": correct,
        "pairs_tied": tied,
        "pairs_inverted": inverted,
        "exact_agreement": exact,
        "within_one_band": within_one,
        "kappa": None,
        "kappa_note": (f"Not computed: {len(rows)} ratings over two categories cannot "
                       "support a weighted kappa. Report the pair ordering only."),
        "limits": [
            "Labels are editorial, not independent examiner ratings.",
            "The active paper bank stops at C1, so nothing here shows C2 coverage "
            "for reading, listening, speaking or the live level check.",
            f"{len(rows)} responses cannot calibrate the evaluator; this tests "
            "separation only.",
        ],
    }


def show_results(path: Path) -> int:
    payload = json.loads(path.read_text(encoding="utf-8"))
    analysis = payload.get("analysis") or analyse(payload.get("model_rows") or [])
    print(f"rows={analysis['rows']} pairs separated={analysis['pairs_separated']} "
          f"tied={analysis['pairs_tied']} inverted={analysis['pairs_inverted']}")
    print(f"exact agreement={analysis['exact_agreement']}/{analysis['rows']}, "
          f"within one band={analysis['within_one_band']}/{analysis['rows']}")
    for pair in analysis["pairs"]:
        print(f"  {pair['task_id']:<14} C1={pair['c1_predicted']} ({pair['c1_score']}) "
              f"C2={pair['c2_predicted']} ({pair['c2_score']}) -> {pair['order']}")
    print(f"kappa: {analysis.get('kappa_note')}")
    for limit in analysis.get("limits", []):
        print(f"limit: {limit}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--suite", default=str(SUITE))
    parser.add_argument("--check", action="store_true",
                        help="validate the suite and print descriptor coverage")
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--attempts", type=int, default=2,
                        help="calls per response when a reply is unusable (default 2)")
    parser.add_argument("--cap", type=int, default=0,
                        help="output-token cap for --live (default: the app's 300)")
    parser.add_argument("--out", help="results path (default docs/backend/c2_results.json)")
    parser.add_argument("--results", help="analyse a results file written by --live")
    args = parser.parse_args()

    suite = load(Path(args.suite))
    if args.live:
        code = check(suite)
        if code:
            return code
        payload = run_live(suite, cap=args.cap, attempts=args.attempts)
        target = (Path(args.out) if args.out else
                  RESULTS if not args.cap else RESULTS.with_name(f"c2_results_cap{args.cap}.json"))
        return show_results(target)
    if args.results:
        return show_results(Path(args.results))
    return check(suite)


if __name__ == "__main__":
    raise SystemExit(main())
