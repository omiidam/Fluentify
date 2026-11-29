"""Entity extraction by regex and gazetteer - no model, no NER weights.

The four entities the pipeline needs are the four a learner actually names:

  word    the term being asked about ("define apple", "معنی سیب", `"set"`)
  level   a CEFR band (A1..C2)
  module  a gazetteer hit over the app's own section names
  code    an error code or an app id the learner pasted (E1234, faq id)

The dictionary is the gazetteer for `word`: a candidate is only accepted when
the KB knows it, so "what does it mean" yields no entity and lands on the
clarify step instead of looking up "it".
"""

import re
from dataclasses import dataclass

from ..text import normalize

CEFR_RE = re.compile(r"\b([abc][12])\b", re.I)
QUOTED_RE = re.compile(r"[\"'`“”«]([^\"'`“”»]{1,60})[\"'`“”»]")
CODE_RE = re.compile(r"\b([A-Z]{1,3}-?\d{2,6})\b")

LOOKUP_TRIGGERS = [
    r"(?:definition|sense)s? of\s+(?P<t>.+)",
    r"(?:what is|what's|whats)\s+(?P<t>.+)",
    r"(?:define|translate|pronounce|pronunciation of|meaning of|what does)\s+(?P<t>.+)",
    r"(?:synonyms?|antonyms?|opposite)\s+(?:of|for)\s+(?P<t>.+)",
    r"(?:مترادف|متضاد|هم\s*معنی)\s*(?:ی|های|ها|کلمه|واژه)?\s*(?P<t>.+)",
    r"(?:examples? (?:with|of|for)|sentences? with)\s+(?P<t>.+)",
    r"(?:forms? of|plural of|past (?:tense|participle)? of)\s+(?P<t>.+)",
    r"معنی\s+(?P<t>.+)",
    r"ترجمه\s*(?:ی|ی\s*)?(?P<t>.+)",
    r"(?P<t>.+?)\s*(?:چیه|چیست|یعنی چی|به انگلیسی|به فارسی)",
]
TRAILING = re.compile(
    r"\s*(?:[?.!،,]|رو|را|بگو|بگید|بگین|لطفا|لطفاً|please|in english|"
    r"in persian|به انگلیسی|به فارسی|چیه|چیست|یعنی|mean|means|"
    r"in a sentence|in sentences)\s*$", re.I)

MODULES = {
    "vocabulary": "vocabulary", "glossary": "vocabulary", "word": "vocabulary",
    "grammar": "grammar", "tense": "grammar", "phrases": "phrases",
    "sentences": "phrases", "listening": "listening", "phonetics": "phonetics",
    "pronunciation": "phonetics", "slang": "slang", "idioms": "idioms",
    "idiom": "idioms", "reading": "reading", "stories": "stories",
    "path": "path", "level check": "assessment", "assessment": "assessment",
    "certificate": "account", "account": "account", "quiz": "weekly",
    "daily": "daily", "books": "books", "library": "books",
}


@dataclass
class Entities:
    word: str | None = None
    level: str | None = None
    module: str | None = None
    code: str | None = None
    quoted: str | None = None
    # The subject of a lookup-shaped question even when the dictionary does not
    # know it ("what does spill the beans mean"): the retrieval query is that
    # phrase, not the framing around it.
    phrase: str | None = None

    def as_dict(self) -> dict:
        return {"word": self.word, "level": self.level,
                "module": self.module, "code": self.code}


def extract(message: str, is_known) -> Entities:
    """`is_known(term) -> bool` is the gazetteer test (dictionary or KB chunk)."""
    text = str(message or "")
    found = Entities()
    quoted = QUOTED_RE.search(text)
    if quoted:
        found.quoted = quoted.group(1).strip()

    level = CEFR_RE.search(text.upper())
    if level:
        found.level = level.group(1).upper()

    code = CODE_RE.search(text)
    if code:
        found.code = code.group(1)

    lowered = normalize(text)
    for name, module in MODULES.items():
        if re.search(r"(?<![\w])" + re.escape(name) + r"(?![\w])", lowered):
            found.module = module
            break

    for pattern in LOOKUP_TRIGGERS:
        match = re.search(pattern, text, re.I)
        if not match:
            continue
        candidate = match.group("t")
        for _ in range(3):
            candidate = TRAILING.sub("", candidate).strip(" \"'`“”«»،,.:;!")
        if 0 < len(candidate) <= 60:
            found.phrase = found.phrase or candidate
            if is_known(candidate):
                found.word = candidate
                break
    if found.word is None and found.quoted and is_known(found.quoted):
        found.word = found.quoted
    if found.word is None:
        # A bare lookup: the whole message is the word ("busy", "سیب", "apple pie").
        solo = TRAILING.sub("", text).strip(" ?!.،,؛;:\"'`“”«»")
        if 0 < len(solo) <= 40 and len(solo.split()) <= 3 and is_known(solo):
            found.word = solo
    return found
