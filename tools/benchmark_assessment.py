#!/usr/bin/env python3
"""Benchmark the writing evaluator against reviewed CEFR labels.

    python3 tools/benchmark_assessment.py --results results.json
    python3 tools/benchmark_assessment.py --live --out results.json

The seed dataset in docs/backend/assessment_benchmark.json is a pipeline
fixture, not a validated CEFR benchmark. Replace its labels with independent,
qualified human ratings before quoting accuracy. --live spends provider credit.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATASET = ROOT / "docs" / "backend" / "assessment_benchmark.json"


def _load() -> dict:
    return json.loads(DATASET.read_text(encoding="utf-8"))


def run_live(cases: list[dict]) -> list[dict]:
    from server.intelligence import assessment, prompts, provider
    if not provider.provider.configured:
        raise SystemExit("ARVAN_AI_API_KEY is not configured; cannot run --live")
    out = []
    for case in cases:
        rubric, _ = assessment.rubric_text(case["target_level"])
        messages = prompts.assessment_messages(
            case["task"], case["response"], case["target_level"], rubric,
            descriptors=assessment.descriptors(case["target_level"]))
        completion = provider.provider.complete(
            messages, max_tokens=prompts.MAX_OUTPUT["assessment"],
            temperature=0.0, json_mode=True)
        validated = assessment._validate(
            assessment._extract_json(completion.text), case["response"],
            case["target_level"])
        result = assessment.engine_level(validated, case["target_level"])
        out.append({
            "id": case["id"], "human": case["human_level"],
            "predicted": result["final_level"], "scores": validated["scores"],
            "human_scores": case.get("human_scores", {}),
            "confidence": validated["confidence"],
            "validity": validated["validity"],
            "input_tokens": completion.input_tokens,
            "output_tokens": completion.output_tokens,
        })
        print(f"{case['id']}: human={case['human_level']} model={result['final_level']} "
              f"tokens={completion.input_tokens + completion.output_tokens}")
    return out


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--results", help="JSON produced by --live")
    parser.add_argument("--live", action="store_true", help="call the provider")
    parser.add_argument("--out", default="benchmark-results.json")
    args = parser.parse_args()
    data = _load()
    if args.live:
        results = run_live(data["cases"])
        Path(args.out).write_text(json.dumps(results, indent=2), encoding="utf-8")
        print(f"wrote {args.out}")
    elif args.results:
        results = json.loads(Path(args.results).read_text(encoding="utf-8"))
    else:
        print(f"{len(data['cases'])} seed case(s); status: {data['status']}")
        print(data["caveat"])
        print("Run with --live, or pass --results from an earlier run.")
        return 0
    from server.intelligence import benchmark
    print(json.dumps(benchmark.report(results), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
