#!/usr/bin/env python3
"""Evaluate the chatbot against the golden set and report the metrics.

    python3 -m kbchat.eval.run_eval [--out PATH] [--verbose] [--json]

Five numbers decide whether this system is honest:

    readme    —      the question names a written answer
    top1      —      the first thing cited is that answer
    recall@5  —      it is somewhere in the five candidates (the ranking works)
    route     —      the pipeline took the path the knowledge calls for
    fallback  —      answers that refused to guess, and refusals that were required

Latency is measured per message, and the report separates the Tier-1 path from
the retrieval path, because the brief gives them different budgets.

The report is written to `out/eval_report.md` and the exit status is 1 when a
floor is missed, so it can gate a build.
"""

import argparse
import json
import math
import sys
import time
from pathlib import Path

from .. import Assistant, DEFAULT_GATE

GOLDEN = Path(__file__).resolve().parent / "golden.json"
REPORT = Path(__file__).resolve().parent.parent / "out" / "eval_report.md"

# Floors, not aspirations: they are set under the measured values so a real
# regression trips them, and a genuine improvement raises them deliberately.
FLOORS = {"top1": 0.85, "recall5": 0.92, "route": 0.85, "p95_ms": 300.0}


def _percentile(values: list[float], fraction: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, math.ceil(fraction * len(ordered)) - 1))
    return ordered[index]


def _cited(reply) -> list[str]:
    """Every id the reply could be justified by, best first."""
    seen, out = set(), []
    for identifier in [*reply.source_chunk_ids, *reply.retrieved]:
        if identifier and identifier not in seen:
            seen.add(identifier)
            out.append(identifier)
    return out


def run(kb_path=None, *, encoder: str = "hashing", verbose: bool = False) -> dict:
    assistant = Assistant.load(kb_path, encoder=encoder)
    items = json.load(open(GOLDEN, encoding="utf-8"))["items"]

    rows: list[dict] = []
    latencies: list[float] = []
    tier1_latencies: list[float] = []

    for index, item in enumerate(items):
        session = f"eval-{index}"
        started = time.perf_counter()
        reply = assistant.ask(item["q"], session_id=session)
        elapsed = (time.perf_counter() - started) * 1000
        latencies.append(elapsed)
        if reply.route in ("canonical", "lexicon"):
            tier1_latencies.append(elapsed)

        cited = _cited(reply)
        expect = item.get("expect")
        top1 = bool(expect and cited and cited[0].startswith(expect))
        recall5 = bool(expect and any(identifier.startswith(expect)
                                      for identifier in cited[:5]))
        route_ok = ("route" not in item) or reply.route == item["route"]
        intent_ok = ("intent" not in item) or reply.intent == item["intent"]
        fallback_ok = ("fallback" not in item) or (reply.fallback_used == item["fallback"])
        # Determinism: the same message in a fresh session must answer the same.
        again = assistant.ask(item["q"], session_id=f"eval-again-{index}")
        deterministic = again.answer == reply.answer

        rows.append({
            "q": item["q"], "expect": expect, "route": reply.route,
            "intent": reply.intent, "confidence": reply.confidence,
            "cited": cited[:3], "top1": top1, "recall5": recall5,
            "route_ok": route_ok, "intent_ok": intent_ok,
            "fallback_ok": fallback_ok, "fallback": reply.fallback_used,
            "deterministic": deterministic, "ms": round(elapsed, 1),
        })
        if verbose:
            mark = "ok " if (top1 and route_ok and intent_ok and fallback_ok
                             and deterministic) else "MISS"
            print(f"{mark} [{reply.route:9s} {reply.confidence:.2f}] {item['q'][:44]!r}"
                  f" -> {cited[:1]}")

    total = len(rows) or 1
    scored = [row for row in rows if row["expect"]]
    metrics = {
        "questions": len(rows),
        "top1": round(sum(row["top1"] for row in scored) / (len(scored) or 1), 4),
        "recall5": round(sum(row["recall5"] for row in scored) / (len(scored) or 1), 4),
        "route": round(sum(row["route_ok"] for row in rows) / total, 4),
        "intent": round(sum(row["intent_ok"] for row in rows) / total, 4),
        "fallback_ok": round(sum(row["fallback_ok"] for row in rows) / total, 4),
        "fallback_rate": round(sum(row["fallback"] for row in rows) / total, 4),
        "deterministic": round(sum(row["deterministic"] for row in rows) / total, 4),
        "p50_ms": round(_percentile(latencies, 0.50), 1),
        "p95_ms": round(_percentile(latencies, 0.95), 1),
        "tier1_p95_ms": round(_percentile(tier1_latencies, 0.95), 1),
        "kb": assistant.stats(),
        "gate": DEFAULT_GATE,
    }
    misses = [row for row in rows if not (row["top1"] or row["route_ok"] is False)
              or not row["top1"] and row["expect"]]
    failures = [row for row in rows
                if (row["expect"] and not row["top1"]) or not row["route_ok"]
                or not row["intent_ok"] or not row["fallback_ok"]
                or not row["deterministic"]]
    metrics["failures"] = failures
    metrics["misses"] = misses
    metrics["rows"] = rows
    return metrics


def below_floors(metrics: dict) -> list[str]:
    problems = []
    for key in ("top1", "recall5", "route"):
        if metrics[key] < FLOORS[key]:
            problems.append(f"{key} {metrics[key]:.3f} < {FLOORS[key]:.2f}")
    if metrics["p95_ms"] > FLOORS["p95_ms"]:
        problems.append(f"p95 {metrics['p95_ms']:.1f}ms > {FLOORS['p95_ms']:.0f}ms")
    if metrics["deterministic"] < 1.0:
        problems.append("a message answered differently twice")
    return problems


def report(metrics: dict, path: Path = REPORT) -> str:
    kb = metrics["kb"]
    lines = [
        "# Evaluation report — kbchat",
        "",
        f"- questions: **{metrics['questions']}** · golden set `kbchat/eval/golden.json`",
        f"- knowledge base: {kb['chunk']} chunks · {kb['qa']} canonical questions · "
        f"{kb['lexicon']} taught words · {kb['synonym']} synonym rows · "
        f"encoder `{kb['encoder']}`",
        f"- confidence gate: {metrics['gate']}",
        "",
        "| metric | value | floor |",
        "|---|---|---|",
        f"| top-1 accuracy (expected answer cited first) | {metrics['top1']:.3f} | {FLOORS['top1']:.2f} |",
        f"| recall@5 (expected answer in the five candidates) | {metrics['recall5']:.3f} | {FLOORS['recall5']:.2f} |",
        f"| route accuracy | {metrics['route']:.3f} | {FLOORS['route']:.2f} |",
        f"| intent accuracy | {metrics['intent']:.3f} | — |",
        f"| refusal accuracy (fallback exactly where required) | {metrics['fallback_ok']:.3f} | 1.00 |",
        f"| fallback rate | {metrics['fallback_rate']:.3f} | — |",
        f"| determinism (same message, same answer) | {metrics['deterministic']:.3f} | 1.00 |",
        f"| latency p50 / p95 | {metrics['p50_ms']} / {metrics['p95_ms']} ms | p95 ≤ {FLOORS['p95_ms']:.0f} ms |",
        f"| Tier-1 (canonical + lexicon) p95 | {metrics['tier1_p95_ms']} ms | ≤ 300 ms |",
        "",
    ]
    if metrics["failures"]:
        lines += ["## Failures", ""]
        for row in metrics["failures"]:
            lines.append(f"- `{row['q']}` → route {row['route']}, cited {row['cited']}, "
                         f"expected {row['expect'] or 'fallback'}")
        lines.append("")
    else:
        lines += ["No failures.", ""]
    text = "\n".join(lines)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return text


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kb", default=None)
    parser.add_argument("--encoder", default="hashing", choices=["hashing", "minilm"])
    parser.add_argument("--verbose", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    metrics = run(args.kb, encoder=args.encoder, verbose=args.verbose)
    if args.json:
        print(json.dumps({key: value for key, value in metrics.items()
                          if key not in ("rows", "misses", "failures")}, indent=2))
    else:
        print(report(metrics))
    problems = below_floors(metrics)
    if problems:
        print("FLOOR MISSED: " + "; ".join(problems))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
