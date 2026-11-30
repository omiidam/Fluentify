"""Shrink the screenshots the site ships.

The captures are taken at device scale 2 (430×900 at 2×, 1280×800 at 1×) so
they stay sharp on a retina phone, but those files are 300–600 KB each and the
site serves nine of them. This resamples to 720 px wide (phone) and 1000 px
wide (desktop) and re-encodes PNG with maximum compression — still crisp at the
sizes the gallery draws them, roughly a third of the bytes.

    python3 website/tools/optimize_images.py

Requires Pillow. It is a build-time convenience, not a site dependency: the
website itself is static files, and the app never needs this.
"""

from __future__ import annotations

import sys
from pathlib import Path

try:
    from PIL import Image
except ImportError:  # pragma: no cover - tooling only
    sys.exit("Pillow is needed for this tool: pip install pillow")

SCREENS = Path(__file__).resolve().parent.parent / "assets" / "img" / "screens"
WIDTHS = {"desktop": 1000, "kids-desktop": 1000}


def main() -> int:
    total_before = total_after = 0
    for path in sorted(SCREENS.glob("*.png")):
        before = path.stat().st_size
        with Image.open(path) as img:
            width = WIDTHS.get(path.stem, 720)
            if img.width > width:
                height = round(img.height * width / img.width)
                img = img.resize((width, height), Image.LANCZOS)
            # A UI screenshot is a handful of flat colours, so a palette encode is
            # both smaller and visually identical here; a straight RGB re-encode
            # of a downscaled capture is usually *larger* than the original.
            img = img.convert("RGB").quantize(colors=256, method=Image.MEDIANCUT, dither=Image.NONE)
            img.save(path, "PNG", optimize=True)
        after = path.stat().st_size
        total_before += before
        total_after += after
        print(f"{path.name:20} {before // 1024:5} KB → {after // 1024:5} KB")
    print(f"{'total':20} {total_before // 1024:5} KB → {total_after // 1024:5} KB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
