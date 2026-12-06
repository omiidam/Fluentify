"""The header strip: can every section be picked up, and does it still work?

Rearranging a toolbar looks solved until it is not: the tile that lands first
opens the wrong panel because the order was applied by rebuilding the markup,
or the section that was hidden at the time is gone for good, or the click that
ends a drag is also read as a tap. These checks answer those.

  python3 -m unittest tests.test_header_order
"""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = (ROOT / "webapp.py").read_text(encoding="utf-8")


def nav() -> str:
    start = SRC.index('<nav class="tools"')
    return SRC[start:SRC.index("</nav>", start)]


def module() -> str:
    start = SRC.index("const HeaderOrder = (function ()")
    return SRC[start:SRC.index("return { apply: apply, key: KEY };", start)]


class HeaderOrderTests(unittest.TestCase):
    def test_every_tile_has_its_own_id(self):
        """The order is stored as ids, so two tiles sharing one is one tile."""
        ids = re.findall(r'<button class="hbtn[^"]*" id="([^"]+)"', nav())
        self.assertGreaterEqual(len(ids), 10, "the header lost its tiles")
        self.assertEqual(len(ids), len(set(ids)), "two header tiles share an id")

    def test_the_order_is_read_back_and_applied(self):
        body = module()
        self.assertIn("fluentify.header.order.v1", body)
        self.assertIn("localStorage.getItem(KEY)", body)
        self.assertIn("localStorage.setItem(KEY,", body)
        self.assertIn("apply();", body, "a saved order is never applied on load")

    def test_a_tile_is_moved_never_rebuilt(self):
        """Moving nodes keeps the onclick and the badge; innerHTML does not."""
        body = module()
        for forbidden in ("innerHTML", "onclick", "outerHTML", "replaceChild"):
            self.assertNotIn(forbidden, body,
                             f"{forbidden} in the reorder would drop a section's handler")
        self.assertIn("insertBefore", body)
        self.assertIn("appendChild", body)

    def test_a_press_that_travels_is_a_scroll_not_a_pickup(self):
        """The row scrolls, so a moving finger must never be read as a pickup."""
        body = module()
        self.assertIn("pointercancel", body)
        self.assertIn("blur", body)
        self.assertIn("SLOP", body, "no distance decides scroll from hold")
        self.assertRegex(body, r"Math\.abs\(e\.clientX - down\.x\) > SLOP")
        self.assertIn("scroll-snap-type: none", SRC.replace("\n", " ")
                      .replace("  ", " ").replace(".tools.ho-pick { ", ".tools.ho-pick { "))
        # nothing takes the gesture away from the strip's own scrolling
        self.assertNotIn("setPointerCapture", body)
        self.assertNotIn("preventDefault", body[body.index("pointermove"):body.index("pointerup")],
                         "a carried tile needed the move prevented; a hold does not")

    def test_the_click_after_a_pickup_is_not_a_tap(self):
        body = module()
        self.assertIn("Date.now() - pickedAt < LEAVE", body)
        self.assertIn("stopPropagation", body)

    def test_a_hold_picks_a_tile_up_and_the_next_tap_places_it(self):
        """Two gestures: the finger only has to stay still for the first."""
        body = module()
        self.assertIn("const HOLD = ", body)
        self.assertIn("function lift(el)", body)
        self.assertIn("function place(target)", body)
        test = (ROOT / "tests" / "test_header_order.py").read_text(encoding="utf-8")
        self.assertIn("insertBefore", body)
        # the seat of the tapped tile is the seat taken, from either side
        self.assertIn("target.after(el)", body)
        self.assertIn("list.insertBefore(el, target)", body)
        # and the tile that was there moves down one rather than being rebuilt
        self.assertNotIn("removeChild", body)

    def test_the_seats_are_drawn_while_a_tile_is_in_hand(self):
        body = module()
        self.assertIn("'ho-target'", body)
        self.assertIn("'ho-pick'", body)
        self.assertIn("aria-pressed", body, "the picked tile says so out loud")
        self.assertIn(".hbtn.ho-target {", SRC)

    def test_a_hidden_tile_keeps_its_place(self):
        """Kids tools are hidden in the adult band; they must not lose their seat."""
        body = module()
        self.assertIn("offsetParent !== null", body)
        self.assertIn("Array.from(rest.values())", body)

    def test_the_lift_is_a_theme_state(self):
        block = SRC[SRC.index(".hbtn.ho-lift {"):]
        block = block[:block.index("}\n") + 2]
        self.assertIn("var(--surf-2)", block)
        self.assertIn("prefers-reduced-motion", SRC)
        self.assertIn("Alt", SRC)  # the keyboard path is documented and present
        self.assertIn("e.altKey", module())


if __name__ == "__main__":
    unittest.main()
