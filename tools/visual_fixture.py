#!/usr/bin/env python3
"""Build a real level result and its stored evaluation for visual verification.

The report is rendered by the page from two things: the result the paper writes
(`fluentify.level.v2.result`) and the evaluation the server stores
(`fluentify.level.ai`). Hand-writing either would verify a layout against data
the app cannot produce, so this tool sits a B1 paper with the page's own engine
(in node, exactly as `tools/check_level.py` does), submits the same answers to
the sitting endpoint's module with a deterministic model double, and writes both
records to one JSON file.

    python3 tools/visual_fixture.py --out /tmp/level-seed.json
    python3 tools/visual_fixture.py --out /tmp/level-seed.json --with-c1
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
WEBAPP = ROOT / "webapp.py"
DOC = ROOT / "level_test.json"

HARNESS = r"""
const fs = require('fs');
const bank = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
__MODULE__

const right = (item) => item.options ? item.answer : (item.accept || [])[0];
const wrong = (item) => item.options ? (item.answer + 1) % 4 : 'not sure';
const MODEL = {
  A1: 'My family is small and we are close. I live with my mother and my sister in a flat near the park. We cook dinner together on Friday and then we watch a movie.',
  A2: 'Last weekend I went to the park with my friend. We walked by the river and then we ate lunch outside. The weather was sunny and warm. I liked the afternoon because we talked for hours.',
  B1: 'The old bazaar is the best place to start because the building is beautiful. Then walk down to the river and take a boat for an hour. The food near the bridge is cheap and very good. Visit the museum if it rains, since it is indoors. Two days is enough for all of this.',
  B2: 'I think phones should be banned in classrooms. They distract students and they stop conversation between lessons. However, a phone is a useful tool for research when the teacher allows it. Most schools already have laptops, so the loss is small. A ban with clear exceptions is better than a total one, although it needs enforcing. Teachers should decide when a screen is allowed. That keeps the rule simple and it keeps the lesson moving.',
  C1: 'Remote work arguably harms young employees, although the effect is not uniform. Junior staff may miss the informal learning that happens in an office, and they might not build the networks that promotion depends on. However, to some extent this reflects poor management rather than remote work itself. Companies that invest in mentoring tend to keep their young staff, and those that do not lose them whether the desk is at home or in the building. The problem is solvable, but not by attendance alone. Training does more than proximity, and it can be measured.',
};

const good = (item) => { const i = ['A1','A2','B1'].indexOf(item.band); return i >= 0; };
const a = Level.blankAttempt();
for (let p = 0; p < Level.partCount(bank, a); p++) {
  Level.partIds(bank, p, a).forEach((id) => {
    const item = bank.items.find((i) => i.id === id);
    a.answers[id] = good(item) ? right(item) : wrong(item);
  });
}
Level.writingIds(bank).forEach((id) => {
  const item = bank.items.find((i) => i.id === id);
  if (good(item)) a.practice.writing[id] = {text: MODEL[item.band]};
});
a.startedAt = Date.parse('2026-12-06T08:30:00.000Z');
a.finishedAt = a.startedAt + 34 * 60 * 1000;
const result = Level.compute(bank, a);
const writing = {};
Object.keys(a.practice.writing || {}).forEach((id) => {
  const text = String((a.practice.writing[id] || {}).text || '').trim();
  if (text) writing[id] = text;
});
console.log(JSON.stringify({result: result, answers: a.answers, writing: writing}));
"""


class Notes:
    """The model double: fixed, evidence-shaped notes, no network."""

    configured = True

    def complete(self, messages, max_tokens=300, temperature=0.2, json_mode=False,
                 reasoning_effort=None, retries=1, **_):
        from server.intelligence import provider
        return provider.Completion(
            text=json.dumps({
                "lvl": "B1",
                "w": {"grammar": "conditionals and passive voice",
                      "vocabulary": "less common collocations",
                      "reading": "inference in longer passages",
                      "listening": "fast connected speech",
                      "writing": "development of the second point"},
                "s": {"reading": "gist and detail",
                      "listening": "clear announcements"},
            }),
            model="fixture", input_tokens=0, output_tokens=0, latency_ms=0)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="/tmp/level-seed.json")
    args = parser.parse_args()

    if not shutil.which("node"):
        print("node is required to sit the paper with the page's own engine")
        return 2

    src = WEBAPP.read_text(encoding="utf-8")
    start = src.index("const Level = (() => {")
    end = src.index("\n})();", start) + len("\n})();")
    module = src[start:end]

    with tempfile.TemporaryDirectory(prefix="level-fixture-") as tmp:
        script = Path(tmp) / "sit.js"
        script.write_text(HARNESS.replace("__MODULE__", module), encoding="utf-8")
        proc = subprocess.run(["node", str(script), str(DOC)],
                              capture_output=True, text=True)
    if proc.returncode != 0:
        print((proc.stdout + proc.stderr).strip())
        return 1
    sitting = json.loads(proc.stdout)

    tmp_db = Path(tempfile.mkdtemp(prefix="level-fixture-db-"))
    os.environ.update(FLUENTIFY_VAR=str(tmp_db), FLUENTIFY_DB=str(tmp_db / "f.sqlite3"),
                      FLUENTIFY_CONTENT_DIR=str(tmp_db / "content"),
                      FLUENTIFY_NO_DOTENV="1")
    os.environ.pop("ARVAN_AI_API_KEY", None)
    from server import db
    from server.intelligence import assessment_sitting
    db.migrate()
    evaluation = assessment_sitting.submit(
        "device:visual-fixture-01",
        {"result": sitting["result"], "answers": sitting["answers"],
         "writing": sitting["writing"]},
        client=Notes())

    payload = {"result": sitting["result"], "ai": evaluation}
    Path(args.out).write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    shutil.rmtree(tmp_db, ignore_errors=True)
    print(f"level {evaluation['overall_cefr_level']} · {evaluation['status']} · "
          f"{len(evaluation['evidence']['tasks'])} evidence rows · {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
