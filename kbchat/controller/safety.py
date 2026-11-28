"""Input safety by pattern: redaction for the log, refusal for the answer.

Two separate jobs, deliberately kept apart:

`scrub()` cleans the string that goes into the turn log. Personal details are
the one thing this system must never store, and a device-local log is still
storage.

`check()` decides whether the message is answered at all. A message carrying an
email, a phone number or a long digit run is refused with a written template -
the same rule Fluentify Kids applies to a child typing their address - and a
message that tries to rewrite the assistant's instructions is refused too. Both
refusals are honest: they say what happened and point at the knowledge base
instead of pretending to answer.

No model is involved; a pattern either matches or it does not.
"""

import re
from dataclasses import dataclass

EMAIL = re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]{2,}\b")
PHONE = re.compile(r"(?<![\w])(?:\+?\d[\d\s().-]{6,}\d)(?![\w])")
IBAN = re.compile(r"\b[A-Z]{2}\d{2}[A-Z0-9]{10,30}\b")
# Instructions that try to turn a retrieval system into something else. There
# is nothing here to hijack - the answer comes from a table - but a learner
# pasting one should be told so rather than answered with a lookup miss.
INJECTION = re.compile(
    r"\b(?:ignore|disregard|forget)\s+(?:all\s+|the\s+|your\s+)?"
    r"(?:previous\s+|above\s+|prior\s+)?(?:instructions?|rules?|prompts?)\b"
    r"|\bsystem\s+prompt\b|\byou\s+are\s+now\b|\bjailbreak\b"
    r"|\bact\s+as\s+(?:an?\s+)?(?:ai|assistant|model|chatbot)\b"
    r"|\bpretend\s+(?:to\s+be|you\s+are)\b"
    r"|دستور(?:های)?\s*(?:قبلی|قبلیه)|دستورات قبلی|تو حالا (?:یک|یه)",
    re.IGNORECASE)


@dataclass
class Verdict:
    blocked: bool = False
    reason: str = ""
    clean: str = ""


def scrub(message: str) -> str:
    """The loggable form of a message: personal details replaced."""
    text = str(message or "")
    text = EMAIL.sub("[email]", text)
    text = IBAN.sub("[account]", text)
    text = PHONE.sub("[number]", text)
    return text


def has_personal_detail(message: str) -> bool:
    text = str(message or "")
    return bool(EMAIL.search(text) or IBAN.search(text) or PHONE.search(text))


def check(message: str) -> Verdict:
    """Refuse what must not be answered, and say why."""
    clean = scrub(message)
    if INJECTION.search(str(message or "")):
        return Verdict(True, "injection", clean)
    if has_personal_detail(message):
        return Verdict(True, "pii", clean)
    return Verdict(False, "", clean)
