"""Agreement metrics for the assessment benchmark.

These are deliberately plain Python: a benchmark that needs a notebook or a
model to interpret is not repeatable. Weighted kappa uses quadratic weights and
treats the CEFR bands as ordered.
"""

from __future__ import annotations

BANDS = ["PRE", "A1", "A2", "B1", "B2", "C1", "C2"]


def agreement(pairs: list[tuple[str, str]]) -> dict:
    pairs = [(str(a), str(b)) for a, b in pairs if a and b]
    if not pairs:
        return {"n": 0, "exact": None, "within_one": None, "mae": None, "kappa": None}
    exact = sum(1 for a, b in pairs if a == b) / len(pairs)
    within = sum(1 for a, b in pairs
                 if abs(BANDS.index(a) - BANDS.index(b)) <= 1) / len(pairs) \
        if all(a in BANDS and b in BANDS for a, b in pairs) else None
    mae = sum(abs(BANDS.index(a) - BANDS.index(b))
              for a, b in pairs) / len(pairs) \
        if all(a in BANDS and b in BANDS for a, b in pairs) else None
    return {"n": len(pairs), "exact": round(exact, 3),
            "within_one": round(within, 3) if within is not None else None,
            "mae": round(mae, 3) if mae is not None else None,
            "kappa": weighted_kappa(pairs)}


def weighted_kappa(pairs: list[tuple[str, str]]) -> float | None:
    if not pairs or not all(a in BANDS and b in BANDS for a, b in pairs):
        return None
    n = len(pairs)
    k = len(BANDS)
    observed = [[0.0] * k for _ in range(k)]
    for human, model in pairs:
        observed[BANDS.index(human)][BANDS.index(model)] += 1
    rows = [sum(row) for row in observed]
    cols = [sum(observed[i][j] for i in range(k)) for j in range(k)]
    total = n * n
    numerator = 0.0
    denominator = 0.0
    for i in range(k):
        for j in range(k):
            weight = ((i - j) ** 2) / ((k - 1) ** 2)
            expected = rows[i] * cols[j] / total
            numerator += weight * observed[i][j]
            denominator += weight * expected
    if denominator == 0:
        return 1.0 if numerator == 0 else 0.0
    return round(1 - numerator / denominator, 3)


def report(results: list[dict]) -> dict:
    """results: [{human, predicted, criterion?, tokens?}]"""
    pairs = [(r.get("human"), r.get("predicted")) for r in results]
    out = agreement(pairs)
    by_criterion = {}
    for name in ("grammar", "vocabulary", "coherence", "task_achievement"):
        vals = [(r.get("human_scores", {}).get(name), r.get("scores", {}).get(name))
                for r in results]
        clean = [(float(a), float(b)) for a, b in vals
                 if a is not None and b is not None]
        if clean:
            by_criterion[name] = {
                "n": len(clean),
                "exact": round(sum(1 for a, b in clean if a == b) / len(clean), 3),
                "mae": round(sum(abs(a - b) for a, b in clean) / len(clean), 3),
            }
    tokens = sum(int(r.get("input_tokens") or 0) + int(r.get("output_tokens") or 0)
                 for r in results)
    out["criteria"] = by_criterion
    out["tokens"] = tokens
    out["avg_tokens"] = round(tokens / len(results), 1) if results else 0
    out["note"] = ("Sample benchmark only. It is not an official CEFR validation; "
                   "labels must be reviewed by qualified examiners before claims.")
    return out
