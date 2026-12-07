#!/usr/bin/env python3
"""Build the calibration PILOT dataset — synthetic, clearly labelled.

    python3 tools/build_calibration_pilot.py

This exists so the calibration pipeline in tools/calibrate_assessment.py can be
run and reviewed before real learner data exists. Every row it writes is
synthetic: a simulated learner with an ability drawn from a fixed seed, and an
item response produced by a one-parameter logistic model around the item's
band. That is enough to exercise item difficulty, item discrimination, the level
confusion matrix and the decision log — and it is not evidence about Fluentify's
items, its evaluator or its learners.

Real data must come from the production database (assessment_evaluations) or
from anonymized, authorized learner sittings, and the calibration report labels
the two sources differently.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from server.intelligence import assessment_engine as engine  # noqa: E402

OUT = ROOT / "docs" / "backend" / "calibration_pilot.json"
BANDS = ["A1", "A2", "B1", "B2", "C1"]
SPREAD = {"A1": -1.6, "A2": -0.8, "B1": 0.0, "B2": 0.8, "C1": 1.6}


def build(seed: int = 20261206, per_band: int = 4) -> dict:
    rng = random.Random(seed)
    items = [i for i in engine.bank()["items"]
             if i["skill"] != "speaking" and i["kind"] != "shortwriting"]
    learners, responses = [], {}

    for band in BANDS:
        for n in range(per_band):
            lid = f"pilot-{band.lower()}-{n + 1}"
            ability = SPREAD[band] + rng.gauss(0, 0.55)
            learners.append({
                "id": lid,
                "reference_level": band,
                "reference_source": "synthetic-pilot",
                "reviewed_by": None,
            })
            row = {}
            for item in items:
                difficulty = SPREAD[item["band"]]
                p = 1.0 / (1.0 + math.exp(-1.7 * (ability - difficulty)))
                row[item["id"]] = 1 if rng.random() < p else 0
            responses[lid] = row

    payload = {
        "version": 1,
        "kind": "pilot",
        "synthetic": True,
        "generator": "tools/build_calibration_pilot.py",
        "seed": seed,
        "per_band": per_band,
        "model": "one-parameter logistic around the item's editorial band",
        "caveat": ("SYNTHETIC DATA, NOT LEARNER DATA. Twenty simulated learners "
                   "with abilities drawn from a fixed seed. Any statistic computed "
                   "from this file describes the simulator, not Fluentify's items. "
                   "It exists to exercise the calibration pipeline so that real "
                   "data can be analysed the day it exists."),
        "item_ids": [i["id"] for i in items],
        "learners": learners,
        "responses": responses,
        "checksum": hashlib.sha256(
            json.dumps(responses, sort_keys=True).encode("utf-8")).hexdigest()[:16],
    }
    payload["counts"] = {
        "learners": len(learners),
        "items": len(items),
        "responses": sum(len(v) for v in responses.values()),
        "by_band": dict(Counter(l["reference_level"] for l in learners)),
    }
    return payload


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, default=20261206)
    parser.add_argument("--per-band", type=int, default=4)
    parser.add_argument("--out", default=str(OUT))
    args = parser.parse_args()

    payload = build(args.seed, args.per_band)
    Path(args.out).write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {Path(args.out).relative_to(ROOT)}: "
          f"{payload['counts']['learners']} synthetic learners, "
          f"{payload['counts']['items']} items, checksum {payload['checksum']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
