"""Input normalization: the cheapest accuracy the pipeline gets.

Five steps, all deterministic and all reversible in the log:

  fold      Persian spelling variants, apostrophes, NFKC, case
  tokenize  words and digits, punctuation away
  repair    a token one edit from a known KB word is offered as a correction
  expand    curated synonyms add terms the KB might use instead
  keep      the original, because the answer quotes it back

Spelling repair is bounded on purpose: a candidate must share the first letter
and be within one edit (two for long words), and only tokens of four letters or
more are touched. Without those limits "form" becomes "farm" and "from".
"""

from dataclasses import dataclass, field

from ..text import (detect_lang, edit_distance, normalize, raw_tokens, stem,
                    terms)


@dataclass
class Normalized:
    raw: str
    text: str
    lang: str
    tokens: list[str] = field(default_factory=list)
    terms: list[str] = field(default_factory=list)
    expansions: list[str] = field(default_factory=list)
    fixes: list[tuple[str, str]] = field(default_factory=list)

    @property
    def all_terms(self) -> list[str]:
        out = list(self.terms)
        for term in self.expansions:
            if term not in out:
                out.append(term)
        return out


class Normalizer:
    def __init__(self, vocab: set[str], synonyms: dict[str, list[str]] | None = None):
        self.vocab = {word for word in vocab if word}
        self.synonyms = {normalize(k): v for k, v in (synonyms or {}).items()}
        # Buckets keyed by (first letter, length): the only tokens worth an
        # edit-distance pass, so repair stays linear in the length of a bucket
        # rather than in the size of the vocabulary.
        self.buckets: dict[tuple[str, int], list[str]] = {}
        for word in self.vocab:
            if len(word) >= 4:
                self.buckets.setdefault((word[0], len(word)), []).append(word)

    def repair(self, token: str) -> str | None:
        if len(token) < 4 or not token.isalpha() and not token.isascii():
            return None
        if token in self.vocab:
            return None
        budget = 2 if len(token) >= 8 else 1
        candidates: list[str] = []
        for length in (len(token) - 1, len(token), len(token) + 1):
            candidates.extend(self.buckets.get((token[0], length), ()))
        best, best_distance = None, budget + 1
        for candidate in candidates:
            distance = edit_distance(token, candidate)
            if distance < best_distance:
                best, best_distance = candidate, distance
        return best

    def run(self, message: str) -> Normalized:
        text = normalize(message)
        tokens = raw_tokens(message)
        fixes: list[tuple[str, str]] = []
        repaired: list[str] = []
        for token in tokens:
            fixed = self.repair(token) if token.isascii() else None
            if fixed and fixed != token:
                fixes.append((token, fixed))
                repaired.append(fixed)
            else:
                repaired.append(token)

        base_terms = terms(text)
        repaired_terms = terms(" ".join(repaired)) if repaired else []
        merged: list[str] = []
        for term in base_terms + repaired_terms:
            if term not in merged:
                merged.append(term)

        expansions: list[str] = []
        for term in merged:
            for extra in self.synonyms.get(term, ()):
                for piece in terms(extra):
                    if piece not in merged and piece not in expansions:
                        expansions.append(piece)

        return Normalized(raw=message, text=text, lang=detect_lang(message),
                          tokens=repaired, terms=merged, expansions=expansions,
                          fixes=fixes)

    def stem(self, token: str) -> str:
        return stem(token)
