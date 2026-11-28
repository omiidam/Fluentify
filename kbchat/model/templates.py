"""Deterministic answer assembly: a template, its slots, and nothing invented.

The brief names Jinja2 (or `str.format`). Jinja2 is not installed in an offline
build, and `str.format` cannot express "render this list as bullets", so this is
a 60-line renderer with the two things answer templates actually need:

    {{answer}}             a slot
    {{items|bullets}}      a slot through one of four filters
    {{#cite}}...{{/cite}}  a block that disappears when the slot is empty

Every template lives in `data/templates.json` with its slots declared, so the
check suite can prove that no template references a slot the Controller never
fills - which is how a slot ends up printed as literal `{{answer}}` to a
learner.
"""

import json
import re
from pathlib import Path

TEMPLATES_FILE = Path(__file__).resolve().parent.parent / "data" / "templates.json"

SLOT = re.compile(r"\{\{\s*([a-z_]+)\s*(?:\|\s*([a-z_]+)\s*)?\}\}")
BLOCK = re.compile(r"\{\{#\s*([a-z_]+)\s*\}\}(.*?)\{\{/\s*\1\s*\}\}", re.S)


def _bullets(value) -> str:
    items = value if isinstance(value, (list, tuple)) else [value]
    return "\n".join(f"- {str(item).strip()}" for item in items if str(item).strip())


def _join(value) -> str:
    items = value if isinstance(value, (list, tuple)) else [value]
    return " · ".join(str(item).strip() for item in items if str(item).strip())


def _lines(value) -> str:
    items = value if isinstance(value, (list, tuple)) else [value]
    return "\n".join(str(item).strip() for item in items if str(item).strip())


def _plain(value) -> str:
    """Strip the **bold** markers for a plain-text channel."""
    return re.sub(r"\*\*(.+?)\*\*", r"\1", str(value))


FILTERS = {"bullets": _bullets, "join": _join, "lines": _lines, "plain": _plain}


class Templates:
    def __init__(self, library: dict):
        self.library = library

    @classmethod
    def load(cls, path: str | Path = TEMPLATES_FILE) -> "Templates":
        with open(path, encoding="utf-8") as handle:
            return cls(json.load(handle)["templates"])

    def ids(self) -> list[str]:
        return sorted(self.library)

    def slots(self, template_id: str) -> list[str]:
        body = self.library.get(template_id, {}).get("body", "")
        names = {name for name, _ in SLOT.findall(body)}
        names |= {name for name, _ in BLOCK.findall(body)}
        return sorted(names)

    def render(self, template_id: str, **slots) -> str:
        """Fill a template. An unknown id renders nothing rather than raising:
        a missing cosmetic template must never take the answer down with it."""
        entry = self.library.get(template_id)
        if not entry:
            return ""
        body = entry["body"]
        for name in BLOCK.findall(body):
            placeholder = name[0]
            pattern = re.compile(
                r"\{\{#\s*" + placeholder + r"\s*\}\}(.*?)\{\{/\s*"
                + placeholder + r"\s*\}\}", re.S)
            value = slots.get(placeholder)
            body = pattern.sub((lambda m: m.group(1)) if value else "", body)

        def fill(match: re.Match) -> str:
            name, filt = match.group(1), match.group(2)
            value = slots.get(name, "")
            if filt:
                return FILTERS[filt](value) if filt in FILTERS else str(value)
            return _lines(value) if isinstance(value, (list, tuple)) else str(value)

        return SLOT.sub(fill, body).strip()

    def missing_slots(self, template_id: str, provided: set[str]) -> list[str]:
        return [name for name in self.slots(template_id) if name not in provided]
