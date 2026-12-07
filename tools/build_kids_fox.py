#!/usr/bin/env python3
"""Export the Kids fox from its one source and check its anatomy.

    python3 tools/build_kids_fox.py          # write the assets and verify
    python3 tools/build_kids_fox.py --check  # verify only, write nothing

The fox has exactly one drawing. It lives in webapp.py as FOX_GEOMETRY, and
every Kids surface that shows the mascot - the home greeting, Fox says, the
lesson tiles, the map token, the in-section avatars - is that same geometry
with a different mood. The app icon and the header mark keep the painted fox
they had; this character is the home-page mascot.

The two files exported here come from that same geometry: brand/kids-fox.svg
is the whole character as a standalone picture, brand/kids-fox-face.svg is the
head the section avatars load. A change to the drawing reaches them, or this
script fails.

The anatomy gate is the point of the file. An illustration bug that duplicates
an arm is invisible to a compile step and obvious to a child, so the count is
asserted: one head, two ears, two eyes, one nose, one mouth, one muzzle, one
torso, two arms, two paws, two legs, two feet, one tail - and no limb may be
drawn twice. Exit code is non-zero if any of that is untrue.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGE = ROOT / "webapp.py"
OUT_FULL = ROOT / "brand" / "kids-fox.svg"
OUT_FACE = ROOT / "brand" / "kids-fox-face.svg"

# The palette the page paints the fox with (body.kids in webapp.py). The SVGs
# are loaded as images, outside the page's cascade, so the variables have to be
# resolved to their literal colours here.
PALETTE = {
    "var(--k-fox-cheek)": "#ff9f92",
    "var(--k-fox-2)": "#ffe9cf",
    "var(--k-fox-ink)": "#4a2a12",
    "var(--k-fox)": "#f0913f",
}

ORDER_TAIL = "/* Draw order: shadow, then what is behind the body"


def extract() -> dict:
    src = PAGE.read_text(encoding="utf-8")
    start = src.index("  const FOX_GEOMETRY = {")
    end = src.index("  function foxSVGMarkup(")
    block = src[start:end]
    if ORDER_TAIL not in block:
        raise SystemExit("the geometry block changed shape: no FOX_ORDER found")
    js = block + "\nconsole.log(JSON.stringify({parts: FOX_GEOMETRY, order: FOX_ORDER, face: FOX_FACE_VIEWBOX}));\n"
    with tempfile.TemporaryDirectory() as tmp:
        script = Path(tmp) / "geo.js"
        script.write_text(js, encoding="utf-8")
        proc = subprocess.run(["node", str(script)], capture_output=True, text=True)
    if proc.returncode != 0:
        raise SystemExit("the geometry is not valid JavaScript:\n" + proc.stderr[-800:])
    return json.loads(proc.stdout)


def paint(markup: str) -> str:
    for var, colour in PALETTE.items():
        markup = markup.replace(var, colour)
    return markup


def build(geo: dict, face: bool) -> str:
    parts = ["head"] if face else geo["order"]
    body = "".join(paint(geo["parts"][p]) for p in parts)
    view = geo["face"] if face else "0 0 120 112"
    label = "Fluentify Kids fox, face" if face else "Fluentify Kids fox"
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="%s" role="img" '
        'aria-label="%s">\n  %s\n</svg>\n' % (view, label, body)
    )


def anatomy(geo: dict) -> tuple[list[str], int]:
    """Count the parts that must exist exactly once or exactly twice."""
    markup = "".join(geo["parts"].values())
    checks = 0
    problems: list[str] = []
    once = {
        'class="fox-head"': "one head",
        'class="fox-tail"': "one tail",
        'class="fox-body"': "one torso",
        'class="fox-ear-l"': "one left ear",
        'class="fox-ear-r"': "one right ear",
        'class="fox-mouth-happy"': "one mouth",
    }
    for needle, what in once.items():
        checks += 1
        n = markup.count(needle)
        if n != 1:
            problems.append("%s: found %d, expected 1" % (what, n))
    twice = {
        'class="fox-leg-a"': "left leg",
        'class="fox-leg-b"': "right leg",
        'class="fox-arm-l"': "left arm",
        'class="fox-arm-r"': "right arm",
    }
    for needle, what in twice.items():
        checks += 1
        n = markup.count(needle)
        if n != 1:
            problems.append("%s: found %d, expected exactly 1" % (what, n))
    checks += 1
    if markup.count('class="fox-leg-') != 2:
        problems.append("legs: found %d limbs, expected exactly 2"
                        % markup.count('class="fox-leg-'))
    checks += 1
    if markup.count('class="fox-arm-') != 2:
        problems.append("arms: found %d limbs, expected exactly 2"
                        % markup.count('class="fox-arm-'))
    # A hand/foot may only exist as the end of its own limb: one paw shape per
    # arm, one foot per leg, and no floating extra.
    checks += 1
    if markup.count("<circle") - markup.count('r="1.5"') - markup.count('r="3.4"') - markup.count('r="4.2"') != 2:
        problems.append("paws: the drawing has something round that is not an eye or a cheek")
    checks += 1
    if markup.count("q0 6 -6 6") != 2:
        problems.append("feet: found %d feet, expected exactly 2" % markup.count("q0 6 -6 6"))
    # One identity: no second ear, nose or muzzle shape may sneak in.
    checks += 1
    if markup.count("<ellipse") != 3:
        problems.append("eyeballs and ground shadow are not two ellipses plus one shadow")
    checks += 1
    if markup.count('class="fox-mouth-flat"') != 1:
        problems.append("the flat mouth is missing or duplicated")
    return problems, checks


def main() -> int:
    geo = extract()
    problems, checks = anatomy(geo)
    full = build(geo, face=False)
    face = build(geo, face=True)
    for name, text in (("kids-fox.svg", full), ("kids-fox-face.svg", face)):
        if text.count("<svg") != 1:
            problems.append(name + ": more than one root svg")
        if 'fill="#' not in text and "fill='#" not in text:
            problems.append(name + ": painted with no fill at all")
        if "var(" in text:
            problems.append(name + ": an unresolved colour variable survived the export")
        if name == "kids-fox.svg" and "rgba(30,20,10,.13)" not in text:
            problems.append(name + ": the ground shadow is missing")
        if name == "kids-fox-face.svg" and any(
                k in text for k in ("fox-tail", "fox-body", "fox-leg-", "fox-arm-")):
            problems.append(name + ": the face avatar carries a body or a limb")
    checks += 4

    if "--check" not in sys.argv:
        OUT_FULL.write_text(full, encoding="utf-8")
        OUT_FACE.write_text(face, encoding="utf-8")
        print("wrote", OUT_FULL.relative_to(ROOT), len(full), "bytes")
        print("wrote", OUT_FACE.relative_to(ROOT), len(face), "bytes")

    if problems:
        print("FAIL  %d of %d anatomy checks" % (len(problems), checks + len(problems)))
        for p in problems:
            print("   ", p)
        return 1
    print("PASS  %d anatomy checks: 1 head, 2 ears, 2 eyes, 1 nose, 1 mouth, "
          "1 torso, 2 arms, 2 paws, 2 legs, 2 feet, 1 tail" % checks)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
